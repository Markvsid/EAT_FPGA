-- Functional VHDL-2008; synchronous reset and accepted-transfer state updates.
-- Orchestrate head/query/key tiles and online state; never allocate a full score matrix.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.eat_config_pkg.all;
use work.eat_types_pkg.all;
use work.eat_math_pkg.all;

entity eat_streaming_attention_engine is
  generic (
    G_ALLOW_STUB_SIM : boolean := false
  );
  port (
    clk_i : in std_logic;
    rst_i : in std_logic;
    cmd_valid_i : in std_logic;
    cmd_ready_o : out std_logic;
    cmd_i : in attention_cmd_t;
    done_valid_o : out std_logic;
    done_ready_i : in std_logic;
    status_o : out status_t;
    m_valid_o : out std_logic;
    m_ready_i : in std_logic;
    m_data_o : out state_beat_t;
    mem_req_valid_o : out std_logic;
    mem_req_ready_i : in std_logic;
    mem_req_o : out mem_req_t;
    mem_rsp_valid_i : in std_logic;
    mem_rsp_ready_o : out std_logic;
    mem_rsp_i : in mem_rsp_t;
    param_req_valid_o : out std_logic;
    param_req_ready_i : in std_logic;
    param_req_o : out param_req_t;
    param_rsp_valid_i : in std_logic;
    param_rsp_ready_o : out std_logic;
    param_rsp_i : in param_rsp_t;
    active_products_o : out unsigned(15 downto 0);
    saturation_events_o : out unsigned(15 downto 0)
  );
end entity;

architecture rtl of eat_streaming_attention_engine is
  constant HEAD_WIDTH : positive := C_WIDTH/C_HEADS;
  -- Explicit single-write/asynchronous-read stores preserve the existing schedule.
  -- Q/K use linear addresses. V is banked by token modulo the attention tile,
  -- providing one independent read per key lane without replicating a whole tensor.
  type qk_memory_t is array(0 to C_MAX_TOKENS*C_WIDTH-1) of std_logic_vector(C_ACT_BITS-1 downto 0);
  constant V_ROWS : positive := (C_MAX_TOKENS+C_ATTENTION_TILE-1)/C_ATTENTION_TILE;
  type v_memory_t is array(0 to V_ROWS*C_WIDTH-1) of std_logic_vector(C_ACT_BITS-1 downto 0);
  type tile_scores_t is array(0 to C_ATTENTION_TILE-1) of score_t;
  type tile_probs_t is array(0 to C_ATTENTION_TILE-1) of exp_t;
  type row_state_t is array(0 to HEAD_WIDTH-1) of av_acc_t;
  type phase_t is (IDLE,LOAD_REQ,LOAD_RSP,INIT_ROW,DOT_FIRST,DOT_PRODUCT,DOT_DRAIN,
    SCORE_RESTORE,SCORE_ROUND,SCORE_MULTIPLY,SCORE_ROUND_SCALED,SCORE_COMMIT,
    MAX_TILE_SEED,MAX_TILE_REDUCE,MAX_TILE_MERGE,EXP_PREPARE,EXP_ROUND,EXP_DISPATCH,EXP_REQ,EXP_RSP,
    DENOMINATOR_MULTIPLY,DENOMINATOR_ROUND,DENOMINATOR_ACCUMULATE,DENOMINATOR_COMMIT,
    VALUE_READ,VALUE_RESTORE,VALUE_MULTIPLY,VALUE_SUM,VALUE_ROUND,VALUE_ADD,VALUE_COMMIT,
    FINALIZE_VALUES,FINAL_DIV_START,FINAL_DIV_WAIT,EMIT,DONE);
  type tile_words_t is array(0 to C_ATTENTION_TILE-1) of signed(63 downto 0);
  signal phase : phase_t := IDLE;
  signal command : attention_cmd_t := C_ATTENTION_CMD_IDLE;
  signal q_memory,k_memory : qk_memory_t;
  signal q_value,k_value : act_t;
  signal v_values : act_vec_t(0 to C_ATTENTION_TILE-1);
  signal load_accept : std_logic;
  attribute ram_style : string;
  attribute ram_style of q_memory,k_memory : signal is "distributed";
  signal plane : natural range 0 to 2 := 0;
  signal load_token : natural range 0 to C_MAX_TOKENS-1 := 0;
  signal load_feature : natural range 0 to C_WIDTH-1 := 0;
  signal head : natural range 0 to C_HEADS-1 := 0;
  signal query_token,key_base : natural range 0 to C_MAX_TOKENS-1 := 0;
  signal key_lane : natural range 0 to C_ATTENTION_TILE-1 := 0;
  signal feature : natural range 0 to HEAD_WIDTH-1 := 0;
  signal output_base : natural range 0 to HEAD_WIDTH-1 := 0;
  signal dot : signed(63 downto 0) := (others=>'0');
  signal dot_product_word : signed(2*C_ACT_BITS-1 downto 0);
  signal scores : tile_scores_t;
  signal tile_maxima : tile_scores_t;
  signal max_span : natural range 1 to C_ATTENTION_TILE;
  signal probabilities : tile_probs_t;
  signal row_max,next_max : score_t;
  signal previous_max_valid : std_logic := '0';
  signal alpha : exp_t;
  signal exponential_index : natural range 0 to C_ATTENTION_TILE := 0;
  signal exp_address : mem_addr_t;
  signal exp_distance, exp_rounded_address : signed(63 downto 0);
  signal denominator : normalizer_t := (others=>'0');
  signal weighted : row_state_t := (others=>(others=>'0'));
  signal output_row : state_vec_t(0 to HEAD_WIDTH-1);
  signal request : mem_req_t;
  signal score_word : signed(63 downto 0);
  signal score_product, denominator_product, weighted_product : signed(127 downto 0);
  signal denominator_sum, contribution, previous_scaled, rounded_contribution, next_value : signed(63 downto 0);
  signal contribution_fits : boolean;
  signal sum_lane : natural range 0 to C_ATTENTION_TILE-1;
  signal value_samples : act_vec_t(0 to C_ATTENTION_TILE-1);
  signal value_words, value_products : tile_words_t;
  signal weighted_sample : av_acc_t;

  signal divide_numerator:wide_t;
  signal divide_ready,divide_valid,divide_zero,divide_overflow:std_logic;
  signal divide_result:wide_t;
begin
  load_accept<=flag(rst_i='0' and phase=LOAD_RSP and mem_rsp_valid_i='1' and
    mem_rsp_i.error='0' and mem_rsp_i.tag=request.tag and fits(signed(mem_rsp_i.data),C_ACT_BITS));
  q_store:process(clk_i)
  begin
    if rising_edge(clk_i) then
      if load_accept='1' and plane=0 then
        q_memory(load_token*C_WIDTH+load_feature)<=std_logic_vector(resize(signed(mem_rsp_i.data),C_ACT_BITS));
      end if;
    end if;
  end process;
  k_store:process(clk_i)
  begin
    if rising_edge(clk_i) then
      if load_accept='1' and plane=1 then
        k_memory(load_token*C_WIDTH+load_feature)<=std_logic_vector(resize(signed(mem_rsp_i.data),C_ACT_BITS));
      end if;
    end if;
  end process;
  q_value<=signed(q_memory(query_token*C_WIDTH+head*HEAD_WIDTH+feature));
  k_value<=signed(k_memory((key_base+key_lane)*C_WIDTH+head*HEAD_WIDTH+feature));
  v_banks:for bank in 0 to C_ATTENTION_TILE-1 generate
    signal memory : v_memory_t;
    attribute ram_style of memory : signal is "distributed";
  begin
    process(clk_i)
    begin
      if rising_edge(clk_i) then
        if load_accept='1' and plane=2 and load_token mod C_ATTENTION_TILE=bank then
          memory((load_token/C_ATTENTION_TILE)*C_WIDTH+load_feature)<=std_logic_vector(resize(signed(mem_rsp_i.data),C_ACT_BITS));
        end if;
      end if;
    end process;
    v_values(bank)<=signed(memory((key_base/C_ATTENTION_TILE)*C_WIDTH+head*HEAD_WIDTH+feature));
  end generate;
  assert phase/=VALUE_READ or key_base mod C_ATTENTION_TILE=0
    report "Attention V bank read requires a tile-aligned key base" severity failure;
  divider:entity work.eat_round_divide(rtl) port map(clk_i=>clk_i,rst_i=>rst_i,s_valid_i=>flag(phase=FINAL_DIV_START),s_ready_o=>divide_ready,
    numerator_i=>divide_numerator,denominator_i=>resize(unsigned(denominator),64),m_valid_o=>divide_valid,m_ready_i=>flag(phase=FINAL_DIV_WAIT),
    quotient_o=>divide_result,divide_by_zero_o=>divide_zero,overflow_o=>divide_overflow);
  active_products_o<=to_unsigned(1,16) when (phase=DOT_FIRST or phase=DOT_PRODUCT) and rst_i='0' else
    to_unsigned(minimum(C_ATTENTION_TILE,command.tokens-key_base),16) when phase=VALUE_MULTIPLY and rst_i='0' else (others=>'0');
  cmd_ready_o<=flag(phase=IDLE) and not rst_i;done_valid_o<=flag(phase=DONE) and not rst_i;
  m_valid_o<=flag(phase=EMIT) and not rst_i;
  mem_req_valid_o<=flag(phase=LOAD_REQ) and not rst_i;mem_req_o<=request;
  mem_rsp_ready_o<=flag(phase=LOAD_RSP) and not rst_i;
  param_req_valid_o<=flag(phase=EXP_REQ) and not rst_i;
  param_req_o<=(CONST_EXP,exp_address,command.ctx.model_bank,(others=>'0'));
  param_rsp_ready_o<=flag(phase=EXP_RSP) and not rst_i;
  process(all)
    variable base : mem_addr_t;
    variable beat : state_beat_t;
  begin
    base:=command.q_addr;if plane=1 then base:=command.k_addr;elsif plane=2 then base:=command.v_addr;end if;
    request<=C_MEM_REQ_IDLE;request.address<=base+load_token*C_WIDTH+load_feature;
    beat:=C_STATE_BEAT_IDLE;beat.ctx:=command.ctx;beat.token:=query_token;beat.feature_base:=head*HEAD_WIDTH+output_base;beat.keep:=(others=>'1');
    beat.last:=flag(query_token+1=command.tokens and head+1=C_HEADS and output_base+C_LANES=HEAD_WIDTH);
    for i in 0 to C_LANES-1 loop if output_base+i<HEAD_WIDTH then beat.data(i):=output_row(output_base+i);end if;end loop;
    m_data_o<=beat;
  end process;
  process(clk_i)
    variable numerator : signed(63 downto 0);
    variable product : signed(127 downto 0);
    variable value_exp : exp_t;
  begin
    if rising_edge(clk_i) then
      saturation_events_o<=(others=>'0');
      if rst_i='1' then phase<=IDLE;status_o<=C_STATUS_IDLE;command<=C_ATTENTION_CMD_IDLE;
      else
        case phase is
          when IDLE => if cmd_valid_i='1' then
            command<=cmd_i;plane<=0;load_token<=0;load_feature<=0;head<=0;query_token<=0;
            if cmd_i.tokens=0 or to_integer(cmd_i.q_shift)<0 or to_integer(cmd_i.q_shift)>16 or
               to_integer(cmd_i.k_shift)<0 or to_integer(cmd_i.k_shift)>16 or to_integer(cmd_i.v_shift)<0 or to_integer(cmd_i.v_shift)>16 or
               to_integer(cmd_i.ctx.model_bank)>=C_MODEL_BANKS or
               to_integer(cmd_i.q_addr)+cmd_i.tokens*C_WIDTH>2**C_MEM_ADDR_BITS or
               to_integer(cmd_i.k_addr)+cmd_i.tokens*C_WIDTH>2**C_MEM_ADDR_BITS or
               to_integer(cmd_i.v_addr)+cmd_i.tokens*C_WIDTH>2**C_MEM_ADDR_BITS then
              status_o<=('0','1','1',ERR_DIMENSION,cmd_i.ctx);phase<=DONE;
            else status_o<=('1','0','0',ERR_NONE,cmd_i.ctx);phase<=LOAD_REQ;end if;
          end if;
          when LOAD_REQ => if mem_req_ready_i='1' then phase<=LOAD_RSP;end if;
          when LOAD_RSP => if mem_rsp_valid_i='1' then
            if mem_rsp_i.error='1' or mem_rsp_i.tag/=request.tag or not fits(signed(mem_rsp_i.data),C_ACT_BITS) then
              status_o<=('0','1','1',ERR_PROTOCOL,command.ctx);phase<=DONE;
            else
              -- The memory write ports accept this same validated response edge.
              if load_feature+1=C_WIDTH then
                load_feature<=0;
                if load_token+1=command.tokens then
                  load_token<=0;
                  if plane=2 then phase<=INIT_ROW;else plane<=plane+1;phase<=LOAD_REQ;end if;
                else load_token<=load_token+1;phase<=LOAD_REQ;end if;
              else load_feature<=load_feature+1;phase<=LOAD_REQ;end if;
            end if;
          end if;
          when INIT_ROW =>
            key_base<=0;key_lane<=0;feature<=0;dot<=(others=>'0');weighted<=(others=>(others=>'0'));denominator<=(others=>'0');previous_max_valid<='0';phase<=DOT_FIRST;
          -- Register the RAM-fed product. Products retain feature order and
          -- throughput; draining the last product adds one cycle per score.
          when DOT_FIRST =>
            dot_product_word<=q_value*k_value;
            if HEAD_WIDTH=1 then phase<=DOT_DRAIN;
            else feature<=feature+1;phase<=DOT_PRODUCT;end if;
          when DOT_PRODUCT =>
            dot<=dot+resize(dot_product_word,64);
            dot_product_word<=q_value*k_value;
            if feature+1=HEAD_WIDTH then phase<=DOT_DRAIN;else feature<=feature+1;end if;
          when DOT_DRAIN =>
            dot<=dot+resize(dot_product_word,64);
            phase<=SCORE_RESTORE;
          -- Four additional cycles per score keep both original rounding points.
          when SCORE_RESTORE =>
            score_word<=shift_left(dot,to_integer(command.q_shift)+to_integer(command.k_shift));
            phase<=SCORE_ROUND;
          when SCORE_ROUND =>
            if not fits(score_word,C_QK_ACC_BITS) then
              status_o<=('0','1','1',ERR_OVERFLOW,command.ctx);phase<=DONE;
            else
              score_word<=rshift_even(score_word,C_STATE_FRAC);
              phase<=SCORE_MULTIPLY;
            end if;
          when SCORE_MULTIPLY =>
            score_product<=score_word*to_signed(185364,64);
            phase<=SCORE_ROUND_SCALED;
          when SCORE_ROUND_SCALED =>
            score_word<=resize(rshift_even(score_product,20),64);
            phase<=SCORE_COMMIT;
          when SCORE_COMMIT =>
            if not fits(score_word,C_SCORE_BITS) then
              status_o<=('0','1','1',ERR_OVERFLOW,command.ctx);phase<=DONE;
            else
              scores(key_lane)<=resize(score_word,C_SCORE_BITS);
              if key_lane+1=C_ATTENTION_TILE or key_base+key_lane+1=command.tokens then phase<=MAX_TILE_SEED;
              else key_lane<=key_lane+1;feature<=0;dot<=(others=>'0');phase<=DOT_FIRST;end if;
            end if;
          -- Only the occupied prefix participates. Each reduction cycle
          -- halves it using one signed comparison per pair.
          when MAX_TILE_SEED =>
            tile_maxima<=scores;
            max_span<=key_lane+1;
            if key_lane=0 then phase<=MAX_TILE_MERGE;
            else phase<=MAX_TILE_REDUCE;end if;
          when MAX_TILE_REDUCE =>
            for i in 0 to (C_ATTENTION_TILE+1)/2-1 loop
              if 2*i<max_span then
                tile_maxima(i)<=tile_maxima(2*i);
                if 2*i+1<C_ATTENTION_TILE then
                  if 2*i+1<max_span and tile_maxima(2*i+1)>tile_maxima(2*i) then
                    tile_maxima(i)<=tile_maxima(2*i+1);
                  end if;
                end if;
              end if;
            end loop;
            max_span<=(max_span+1)/2;
            if max_span=2 then phase<=MAX_TILE_MERGE;end if;
          when MAX_TILE_MERGE =>
            if previous_max_valid='1' and row_max>tile_maxima(0) then next_max<=row_max;
            else next_max<=tile_maxima(0);end if;
            exponential_index<=0;probabilities<=(others=>(others=>'0'));phase<=EXP_PREPARE;
          when EXP_PREPARE =>
            -- Register the negated score delta and the rounded address.
            -- Each exponential entry takes two more cycles before dispatch.
            if exponential_index=0 then
              if previous_max_valid='0' then exp_distance<=to_signed(65552,64);
              else exp_distance<=resize(next_max,64)-resize(row_max,64);end if;
            else exp_distance<=resize(next_max,64)-resize(scores(exponential_index-1),64);end if;
            phase<=EXP_ROUND;
          when EXP_ROUND =>
            exp_rounded_address<=rshift_even(exp_distance,C_STATE_FRAC-8);
            phase<=EXP_DISPATCH;
          when EXP_DISPATCH =>
            if exp_rounded_address>4096 then
              if exponential_index=0 then alpha<=(others=>'0');else probabilities(exponential_index-1)<=(others=>'0');end if;
              if exponential_index=C_ATTENTION_TILE or key_base+exponential_index=command.tokens then phase<=DENOMINATOR_MULTIPLY;
              else exponential_index<=exponential_index+1;phase<=EXP_PREPARE;end if;
            else exp_address<=resize(unsigned(exp_rounded_address),C_MEM_ADDR_BITS);phase<=EXP_REQ;end if;
          when EXP_REQ => if param_req_ready_i='1' then phase<=EXP_RSP;end if;
          when EXP_RSP => if param_rsp_valid_i='1' then
            if param_rsp_i.error='1' or param_rsp_i.tag/=0 or unsigned(param_rsp_i.data)>2**C_EXP_FRAC then
              status_o<=('0','1','1',ERR_PROTOCOL,command.ctx);phase<=DONE;
            else
              value_exp:=resize(unsigned(param_rsp_i.data),C_EXP_BITS);
              if exponential_index=0 then alpha<=value_exp;else probabilities(exponential_index-1)<=value_exp;end if;
              if exponential_index=C_ATTENTION_TILE or key_base+exponential_index=command.tokens then phase<=DENOMINATOR_MULTIPLY;
              else exponential_index<=exponential_index+1;phase<=EXP_PREPARE;end if;
            end if;
          end if;
          when DENOMINATOR_MULTIPLY =>
            denominator_product<=resize(denominator,64)*signed(resize(alpha,64));
            phase<=DENOMINATOR_ROUND;
          when DENOMINATOR_ROUND =>
            denominator_sum<=resize(rshift_even(denominator_product,C_EXP_FRAC),64);
            sum_lane<=0;
            phase<=DENOMINATOR_ACCUMULATE;
          when DENOMINATOR_ACCUMULATE =>
            denominator_sum<=denominator_sum+signed(resize(probabilities(sum_lane),64));
            if sum_lane+1=C_ATTENTION_TILE or key_base+sum_lane+1=command.tokens then
              phase<=DENOMINATOR_COMMIT;
            else sum_lane<=sum_lane+1;end if;
          when DENOMINATOR_COMMIT =>
            if not fits(denominator_sum,C_NORMALIZER_BITS) or denominator_sum<=0 then
              status_o<=('0','1','1',ERR_OVERFLOW,command.ctx);phase<=DONE;
            else
              denominator<=resize(denominator_sum,C_NORMALIZER_BITS);
              feature<=0;row_max<=next_max;previous_max_valid<='1';phase<=VALUE_READ;
            end if;
          -- Register RAM reads, products, and rounding separately. Both sums
          -- still add valid lanes in ascending order, one lane per cycle.
          when VALUE_READ =>
            for i in 0 to C_ATTENTION_TILE-1 loop
              if key_base+i<command.tokens then value_samples(i)<=v_values(i);
              else value_samples(i)<=(others=>'0');end if;
            end loop;
            weighted_sample<=weighted(feature);
            phase<=VALUE_RESTORE;
          when VALUE_RESTORE =>
            for i in 0 to C_ATTENTION_TILE-1 loop
              value_words(i)<=shift_left(resize(value_samples(i),64),to_integer(command.v_shift));
            end loop;
            phase<=VALUE_MULTIPLY;
          when VALUE_MULTIPLY =>
            for i in 0 to C_ATTENTION_TILE-1 loop
              product:=signed(resize(probabilities(i),64))*value_words(i);
              value_products(i)<=resize(product,64);
            end loop;
            weighted_product<=resize(weighted_sample,64)*signed(resize(alpha,64));
            contribution<=(others=>'0');sum_lane<=0;phase<=VALUE_SUM;
          when VALUE_SUM =>
            contribution<=contribution+value_products(sum_lane);
            if sum_lane+1=C_ATTENTION_TILE or key_base+sum_lane+1=command.tokens then
              phase<=VALUE_ROUND;
            else sum_lane<=sum_lane+1;end if;
          when VALUE_ROUND =>
            previous_scaled<=resize(rshift_even(weighted_product,C_EXP_FRAC),64);
            rounded_contribution<=rshift_even(contribution,C_EXP_FRAC);
            contribution_fits<=fits(contribution,62);
            phase<=VALUE_ADD;
          when VALUE_ADD =>
            next_value<=previous_scaled+rounded_contribution;
            phase<=VALUE_COMMIT;
          when VALUE_COMMIT =>
            if not contribution_fits or not fits(next_value,C_AV_ACC_BITS) then status_o<=('0','1','1',ERR_OVERFLOW,command.ctx);phase<=DONE;
            else
              weighted(feature)<=resize(next_value,C_AV_ACC_BITS);
              if feature+1=HEAD_WIDTH then
                if key_base+C_ATTENTION_TILE>=command.tokens then feature<=0;phase<=FINALIZE_VALUES;
                else key_base<=key_base+C_ATTENTION_TILE;key_lane<=0;feature<=0;dot<=(others=>'0');phase<=DOT_FIRST;end if;
              else feature<=feature+1;phase<=VALUE_READ;end if;
            end if;
          when FINALIZE_VALUES =>
            numerator:=shift_left(resize(weighted(feature),64),C_EXP_FRAC);
            if not fits(numerator,62) or denominator<=0 then status_o<=('0','1','1',ERR_OVERFLOW,command.ctx);phase<=DONE;
            else divide_numerator<=numerator;phase<=FINAL_DIV_START;end if;
          when FINAL_DIV_START => if divide_ready='1' then phase<=FINAL_DIV_WAIT;end if;
          when FINAL_DIV_WAIT => if divide_valid='1' then
            if divide_zero='1' or divide_overflow='1' then status_o<=('0','1','1',ERR_OVERFLOW,command.ctx);phase<=DONE;
            else
              output_row(feature)<=sat(divide_result,C_STATE_BITS);
              if not fits(divide_result,C_STATE_BITS) then saturation_events_o<=to_unsigned(1,16);end if;
              if feature+1=HEAD_WIDTH then output_base<=0;phase<=EMIT;else feature<=feature+1;phase<=FINALIZE_VALUES;end if;
            end if;
          end if;
          when EMIT => if m_ready_i='1' then
            if output_base+C_LANES<HEAD_WIDTH then output_base<=output_base+C_LANES;
            elsif head+1<C_HEADS then head<=head+1;phase<=INIT_ROW;
            elsif query_token+1<command.tokens then head<=0;query_token<=query_token+1;phase<=INIT_ROW;
            else status_o<=('0','1','0',ERR_NONE,command.ctx);phase<=DONE;end if;
          end if;
          when DONE => if done_ready_i='1' then phase<=IDLE;status_o<=C_STATUS_IDLE;end if;
        end case;
      end if;
    end if;
  end process;
end architecture;
