-- Functional VHDL-2008; synchronous reset and accepted-transfer state updates.
-- Two-pass row norm: mean square, epsilon168, rsqrt LUT/parity, Q14 gamma and saturation.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.eat_config_pkg.all;
use work.eat_types_pkg.all;
use work.eat_math_pkg.all;

entity eat_vector_engine is
  generic (
    G_ALLOW_STUB_SIM : boolean := false;
    G_OPERATION : string := "rmsnorm"
  );
  port (
    clk_i : in std_logic;
    rst_i : in std_logic;
    cmd_valid_i : in std_logic;
    cmd_ready_o : out std_logic;
    cmd_i : in vector_cmd_t;
    done_valid_o : out std_logic;
    done_ready_i : in std_logic;
    status_o : out status_t;
    s_valid_i : in std_logic;
    s_ready_o : out std_logic;
    s_data_i : in state_beat_t;
    m_valid_o : out std_logic;
    m_ready_i : in std_logic;
    m_data_o : out state_beat_t;
    param_req_valid_o : out std_logic;
    param_req_ready_i : in std_logic;
    param_req_o : out param_req_t;
    param_rsp_valid_i : in std_logic;
    param_rsp_ready_o : out std_logic;
    param_rsp_i : in param_rsp_t;
    saturation_events_o : out unsigned(15 downto 0)
  );
end entity;

architecture rtl of eat_vector_engine is
  type phase_t is (IDLE,COLLECT,COLLECT_DRAIN,PREPARE_ROW,VAR_DIV_START,VAR_DIV_WAIT,VAR_EXPONENT,VAR_INDEX,RSQRT_REQ,RSQRT_RSP,RSQRT_ODD_WAIT,RSQRT_SCALE,RSQRT_SHIFT,VALUE_PREPARE,VALUE_REQ,VALUE_RSP,
                   NORM_MULTIPLY,NORM_MULTIPLY_WAIT,NORM_ROUND,NORM_GAMMA_MULTIPLY,NORM_GAMMA_WAIT,NORM_GAMMA_ROUND,
                   NORM_SATURATE,NORM_WRITE,KNOT_REQ,KNOT_RSP,KNOT_MULTIPLY,KNOT_MULTIPLY_WAIT,KNOT_ROUND,KNOT_WRITE,EMIT,DONE);
  signal phase : phase_t := IDLE;
  signal command : vector_cmd_t := C_VECTOR_CMD_IDLE;
  signal results : state_vec_t(0 to C_MAX_MATRIX_COLS-1);
  signal input_values : state_vec_t(0 to C_LANES-1);
  signal feature_value : state_t;
  attribute ram_style : string;
  signal row : natural range 0 to C_MAX_TOKENS-1 := 0;
  signal input_base,feature,output_base : natural range 0 to C_MAX_MATRIX_COLS-1 := 0;
  signal sum_squares,coefficient : signed(63 downto 0) := (others=>'0');
  signal variance : unsigned(63 downto 0) := (others=>'0');
  signal power : integer range -24 to 39 := 0;
  -- Variance -> leading-one exponent -> LUT index is split over VAR_DIV_WAIT,
  -- VAR_EXPONENT and VAR_INDEX, once per row.
  signal variance_exponent : natural range 0 to 63 := 0;
  signal request_reg : param_req_t := C_PARAM_REQ_IDLE;
  signal knot_index : natural range 0 to 7 := 0;
  signal first_knot : state_t;

  -- One feature remains in flight until NORM_WRITE. Reset discards it by
  -- returning to IDLE, so these datapath registers do not need reset values.
  -- Operands are held at their proven widths: features and gamma fit state_t
  -- (VALUE_RSP checks gamma), so each product is the same exact integer as
  -- the former 64x64 product. The products are free-running two-register
  -- pipelines with no reset or enable, so Vivado can place the registers in
  -- the DSP cascade; the *_WAIT phases hold operands stable while they fill.
  signal norm_input, norm_gamma : state_t;
  signal norm_product, norm_rounded : signed(63 downto 0);
  signal norm_product_stage : signed(C_STATE_BITS+63 downto 0);
  signal norm_gamma_stage : signed(C_STATE_BITS+63 downto 0);
  signal norm_gamma_product : signed(127 downto 0);
  signal norm_result : signed(63 downto 0);
  signal norm_output : state_t;
  signal norm_saturated : boolean;

  -- Per-row coefficient: odd powers scale the rsqrt LUT value by
  -- 759250125/2**30 (1/sqrt(2) in Q30), then shift by half the power. Split
  -- over RSQRT_ODD_WAIT/RSQRT_SCALE/RSQRT_SHIFT so the barrel shift does not
  -- feed the norm multiplier DSP input in the same cycle.
  signal rsqrt_raw : signed(31 downto 0);
  signal rsqrt_odd_product : signed(62 downto 0);
  signal rsqrt_scaled : signed(63 downto 0);
  signal rsqrt_half_power : integer range -12 to 19 := 0;

  -- PWL: frac is in 0..2**C_STATE_FRAC and the knot difference fits
  -- C_STATE_BITS+1 bits, so the interpolation product needs no 64-bit multiply.
  signal knot_term : signed(C_STATE_BITS downto 0);
  signal knot_frac : signed(C_STATE_FRAC+1 downto 0);
  signal knot_product_stage, knot_product : signed(C_STATE_BITS+C_STATE_FRAC+2 downto 0);
  signal knot_value : signed(63 downto 0);

  -- Sum-of-squares pipeline: masked lanes -> squares -> pair sums -> beat
  -- sum -> row accumulator. COLLECT_DRAIN waits for it before the division.
  -- |x| <= 2**23 gives x*x <= 2**46, so a row of C_MAX_MATRIX_COLS features
  -- stays below 2**63 and the former per-beat 63-bit check cannot fail.
  constant C_SQ_BITS : natural := 2*C_STATE_BITS;
  type sq_vec_t is array(natural range <>) of signed(C_SQ_BITS-1 downto 0);
  type pair_vec_t is array(natural range <>) of signed(C_SQ_BITS downto 0);
  signal sq_input : state_vec_t(0 to C_LANES-1);
  signal sq_terms : sq_vec_t(0 to C_LANES-1);
  signal pair_sums : pair_vec_t(0 to C_LANES/2-1);
  signal beat_sum : signed(C_SQ_BITS+2 downto 0);
  signal sq_input_valid,sq_terms_valid,pair_valid,beat_valid : std_logic := '0';

  signal divide_ready,divide_valid,divide_zero,divide_overflow : std_logic;
  signal divide_result : wide_t;
begin
  -- Collection writes one word per lane, while calculation reads one feature.
  -- Keeping the read asynchronous preserves the existing row schedule.
  input_banks:for lane in 0 to C_LANES-1 generate
    signal memory : state_vec_t(0 to (C_MAX_MATRIX_COLS+C_LANES-1)/C_LANES-1);
    attribute ram_style of memory : signal is "distributed";
  begin
    process(clk_i)
    begin
      if rising_edge(clk_i) then
        if rst_i='0' and phase=COLLECT and s_valid_i='1' and input_base+lane<command.features then
          memory(input_base/C_LANES)<=s_data_i.data(lane);
        end if;
      end if;
    end process;
    input_values(lane)<=memory(feature/C_LANES);
  end generate;
  feature_value<=input_values(feature mod C_LANES);
  norm_divider:if G_OPERATION="rmsnorm" generate
    divider:entity work.eat_round_divide(rtl) port map(clk_i=>clk_i,rst_i=>rst_i,
      s_valid_i=>flag(phase=VAR_DIV_START),s_ready_o=>divide_ready,numerator_i=>sum_squares,denominator_i=>to_unsigned(command.features,64),
      m_valid_o=>divide_valid,m_ready_i=>flag(phase=VAR_DIV_WAIT),quotient_o=>divide_result,divide_by_zero_o=>divide_zero,overflow_o=>divide_overflow);
  end generate;
  assert C_LANES=8 report "Sum-of-squares pipeline assumes eight lanes" severity failure;
  assert C_MAX_MATRIX_COLS<=2**(63-2*(C_STATE_BITS-1))
    report "Row sum of squares may exceed 63 bits" severity failure;
  sum_pipeline:process(clk_i)
    variable quad : signed(C_SQ_BITS+1 downto 0);
  begin
    if rising_edge(clk_i) then
      if rst_i='1' or (phase/=COLLECT and phase/=COLLECT_DRAIN) then
        sq_input_valid<='0';sq_terms_valid<='0';pair_valid<='0';beat_valid<='0';
      else
        sq_input_valid<=flag(phase=COLLECT and s_valid_i='1');
        sq_terms_valid<=sq_input_valid;pair_valid<=sq_terms_valid;beat_valid<=pair_valid;
      end if;
      -- Enabled only while collecting, so simulation does not evaluate the
      -- multiplies every cycle; the enables become DSP/register clock enables.
      if G_OPERATION="rmsnorm" and (phase=COLLECT or phase=COLLECT_DRAIN) then
        for lane in 0 to C_LANES-1 loop
          if input_base+lane<command.features then sq_input(lane)<=s_data_i.data(lane);
          else sq_input(lane)<=(others=>'0');end if;
          sq_terms(lane)<=sq_input(lane)*sq_input(lane);
        end loop;
        for pair in 0 to C_LANES/2-1 loop
          pair_sums(pair)<=resize(sq_terms(2*pair),C_SQ_BITS+1)+resize(sq_terms(2*pair+1),C_SQ_BITS+1);
        end loop;
        quad:=resize(pair_sums(0),C_SQ_BITS+2)+resize(pair_sums(1),C_SQ_BITS+2);
        beat_sum<=resize(quad,C_SQ_BITS+3)+resize(resize(pair_sums(2),C_SQ_BITS+2)+resize(pair_sums(3),C_SQ_BITS+2),C_SQ_BITS+3);
      end if;
      if rst_i='1' or phase=IDLE or phase=EMIT then sum_squares<=(others=>'0');
      elsif beat_valid='1' then sum_squares<=sum_squares+resize(beat_sum,64);end if;
    end if;
  end process;
  product_pipeline:process(clk_i)
  begin
    if rising_edge(clk_i) then
      -- Each product is enabled only in the phases that consume it (the
      -- operands are stable there), which keeps simulation from multiplying
      -- every cycle and maps to DSP register clock enables.
      if G_OPERATION="rmsnorm" then
        if phase=NORM_MULTIPLY or phase=NORM_MULTIPLY_WAIT then
          norm_product_stage<=norm_input*coefficient;
          norm_product<=resize(norm_product_stage,64);
        end if;
        if phase=NORM_GAMMA_MULTIPLY or phase=NORM_GAMMA_WAIT then
          norm_gamma_stage<=norm_rounded*norm_gamma;
          norm_gamma_product<=resize(norm_gamma_stage,128);
        end if;
        if phase=RSQRT_ODD_WAIT then rsqrt_odd_product<=rsqrt_raw*to_signed(759250125,31);end if;
      end if;
      if G_OPERATION="pwl" and (phase=KNOT_MULTIPLY or phase=KNOT_MULTIPLY_WAIT) then
        knot_product_stage<=knot_term*knot_frac;
        knot_product<=knot_product_stage;
      end if;
    end if;
  end process;
  assert G_OPERATION="rmsnorm" or G_OPERATION="position" or G_OPERATION="pwl" report "Invalid vector specialization" severity failure;
  cmd_ready_o<=flag(phase=IDLE) and not rst_i;
  done_valid_o<=flag(phase=DONE) and not rst_i;
  s_ready_o<=flag(phase=COLLECT) and not rst_i;
  m_valid_o<=flag(phase=EMIT) and not rst_i;
  param_req_valid_o<=flag(phase=RSQRT_REQ or phase=VALUE_REQ or phase=KNOT_REQ) and not rst_i;
  param_req_o<=request_reg;
  param_rsp_ready_o<=flag(phase=RSQRT_RSP or phase=VALUE_RSP or phase=KNOT_RSP) and not rst_i;
  process(all)
    variable beat : state_beat_t;
  begin
    beat:=C_STATE_BEAT_IDLE;beat.token:=row;beat.feature_base:=output_base;beat.ctx:=command.ctx;
    beat.last:=flag(row+1=command.tokens and output_base+C_LANES>=command.features);
    for lane in 0 to C_LANES-1 loop
      if output_base+lane<command.features then beat.data(lane):=results(output_base+lane);beat.keep(lane):='1';end if;
    end loop;
    m_data_o<=beat;
  end process;
  process(clk_i)
    variable var_signed,result_value : signed(63 downto 0);
    variable exponent,shift_amount,half_power,index_value,frac : integer;
    variable bad,finished_value,saturation_occurred : boolean;
  begin
    if rising_edge(clk_i) then
      saturation_events_o<=(others=>'0');
      if rst_i='1' then phase<=IDLE;status_o<=C_STATUS_IDLE;command<=C_VECTOR_CMD_IDLE;
      else
        finished_value:=false;saturation_occurred:=false;
        case phase is
          when IDLE => if cmd_valid_i='1' then
            command<=cmd_i;row<=0;input_base<=0;
            status_o<=('1','0','0',ERR_NONE,cmd_i.ctx);
            if cmd_i.tokens=0 or cmd_i.features=0 or to_integer(cmd_i.ctx.model_bank)>=C_MODEL_BANKS or
               (G_OPERATION="position" and to_integer(cmd_i.gamma_addr)+cmd_i.tokens*cmd_i.features>2**C_MEM_ADDR_BITS) or
               (G_OPERATION="rmsnorm" and to_integer(cmd_i.gamma_addr)+cmd_i.features>2**C_MEM_ADDR_BITS) then
              phase<=DONE;status_o<=('0','1','1',ERR_DIMENSION,cmd_i.ctx);
            else phase<=COLLECT;end if;
          end if;
          when COLLECT => if s_valid_i='1' then
            bad:=s_data_i.ctx/=command.ctx or s_data_i.token/=row or s_data_i.feature_base/=input_base or
              s_data_i.last/=flag(row+1=command.tokens and input_base+C_LANES>=command.features);
            for lane in 0 to C_LANES-1 loop
              if input_base+lane<command.features then
                if s_data_i.keep(lane)/='1' then bad:=true;end if;
              elsif s_data_i.keep(lane)/='0' then bad:=true;end if;
            end loop;
            if bad then status_o<=('0','1','1',ERR_PROTOCOL,command.ctx);phase<=DONE;
            elsif input_base+C_LANES>=command.features then phase<=COLLECT_DRAIN;feature<=0;
            else input_base<=input_base+C_LANES;end if;
          end if;
          when COLLECT_DRAIN =>
            if sq_input_valid='0' and sq_terms_valid='0' and pair_valid='0' and beat_valid='0' then phase<=PREPARE_ROW;end if;
          when PREPARE_ROW =>
            if G_OPERATION="rmsnorm" then phase<=VAR_DIV_START;else phase<=VALUE_PREPARE;end if;
          when VAR_DIV_START => if divide_ready='1' then phase<=VAR_DIV_WAIT;end if;
          when VAR_DIV_WAIT => if G_OPERATION="rmsnorm" and divide_valid='1' then
            if divide_zero='1' or divide_overflow='1' then status_o<=('0','1','1',ERR_OVERFLOW,command.ctx);phase<=DONE;
            else
              var_signed:=divide_result+C_NORM_EPSILON_Q24;
              variance<=unsigned(var_signed);phase<=VAR_EXPONENT;
            end if;
          end if;
          when VAR_EXPONENT =>
            exponent:=0;for i in 0 to 63 loop if variance(i)='1' then exponent:=i;end if;end loop;
            variance_exponent<=exponent;power<=exponent-24;phase<=VAR_INDEX;
          when VAR_INDEX =>
            if G_OPERATION="rmsnorm" then
              shift_amount:=variance_exponent-10;
              if shift_amount>=0 then index_value:=to_integer(shift_right(variance,shift_amount))-1024;
              else index_value:=to_integer(shift_left(variance,-shift_amount))-1024;end if;
              request_reg<=(CONST_RSQRT,to_unsigned(index_value,C_MEM_ADDR_BITS),command.ctx.model_bank,(others=>'0'));
            end if;
            phase<=RSQRT_REQ;
          when RSQRT_REQ => if param_req_ready_i='1' then phase<=RSQRT_RSP;end if;
          when RSQRT_RSP => if G_OPERATION="rmsnorm" and param_rsp_valid_i='1' then
            if param_rsp_i.error='1' or param_rsp_i.tag/=request_reg.tag or unsigned(param_rsp_i.data)>2**30 then
              status_o<=('0','1','1',ERR_PROTOCOL,command.ctx);phase<=DONE;
            else
              -- The check above bounds the LUT value to 0..2**30.
              rsqrt_raw<=resize(signed(param_rsp_i.data),32);
              half_power:=power/2;if power<0 and power mod 2/=0 then half_power:=half_power-1;end if;
              rsqrt_half_power<=half_power;phase<=RSQRT_ODD_WAIT;
            end if;
          end if;
          when RSQRT_ODD_WAIT => phase<=RSQRT_SCALE;
          when RSQRT_SCALE =>
            if power mod 2/=0 then rsqrt_scaled<=resize(rshift_even(rsqrt_odd_product,30),64);
            else rsqrt_scaled<=resize(rsqrt_raw,64);end if;
            phase<=RSQRT_SHIFT;
          when RSQRT_SHIFT =>
            if G_OPERATION="rmsnorm" then coefficient<=shift_even(rsqrt_scaled,rsqrt_half_power);end if;
            phase<=VALUE_PREPARE;
          when VALUE_PREPARE =>
            request_reg.tag<=(others=>'0');request_reg.bank<=command.ctx.model_bank;
            if G_OPERATION="rmsnorm" then
              request_reg.kind<=CONST_GAMMA;request_reg.address<=command.gamma_addr+feature;phase<=VALUE_REQ;
            elsif G_OPERATION="position" then
              request_reg.kind<=CONST_POSITION;request_reg.address<=command.gamma_addr+row*command.features+feature;phase<=VALUE_REQ;
            else
              if feature_value<-4*2**C_STATE_FRAC then results(feature)<=(others=>'0');finished_value:=true;
              elsif feature_value>4*2**C_STATE_FRAC then results(feature)<=feature_value;finished_value:=true;
              else
                index_value:=to_integer(shift_right(feature_value,C_STATE_FRAC))+4;
                if index_value<0 then index_value:=0;elsif index_value>7 then index_value:=7;end if;
                knot_index<=index_value;request_reg.kind<=CONST_PWL;request_reg.address<=to_unsigned(index_value,C_MEM_ADDR_BITS);phase<=VALUE_REQ;
              end if;
            end if;
          when VALUE_REQ => if param_req_ready_i='1' then phase<=VALUE_RSP;end if;
          when VALUE_RSP => if param_rsp_valid_i='1' then
            if param_rsp_i.error='1' or param_rsp_i.tag/=request_reg.tag or not fits(signed(param_rsp_i.data),C_STATE_BITS) then
              status_o<=('0','1','1',ERR_PROTOCOL,command.ctx);phase<=DONE;
            elsif G_OPERATION="rmsnorm" then
              norm_input<=feature_value;
              norm_gamma<=resize(signed(param_rsp_i.data),C_STATE_BITS);
              phase<=NORM_MULTIPLY;
            elsif G_OPERATION="position" then
              result_value:=resize(feature_value,64)+signed(param_rsp_i.data);
              results(feature)<=sat(result_value,C_STATE_BITS);finished_value:=true;saturation_occurred:=not fits(result_value,C_STATE_BITS);
            else first_knot<=resize(signed(param_rsp_i.data),C_STATE_BITS);request_reg.address<=request_reg.address+1;phase<=KNOT_REQ;end if;
          end if;
          when NORM_MULTIPLY => phase<=NORM_MULTIPLY_WAIT;
          when NORM_MULTIPLY_WAIT => phase<=NORM_ROUND;
          when NORM_ROUND =>
            if G_OPERATION/="rmsnorm" then null;
            elsif not fits(norm_product,63) then
              status_o<=('0','1','1',ERR_OVERFLOW,command.ctx);phase<=DONE;
            else
              norm_rounded<=rshift_even(norm_product,30);
              phase<=NORM_GAMMA_MULTIPLY;
            end if;
          when NORM_GAMMA_MULTIPLY => phase<=NORM_GAMMA_WAIT;
          when NORM_GAMMA_WAIT => phase<=NORM_GAMMA_ROUND;
          when NORM_GAMMA_ROUND =>
            if G_OPERATION/="rmsnorm" then null;
            elsif not fits(norm_gamma_product,63) then
              status_o<=('0','1','1',ERR_OVERFLOW,command.ctx);phase<=DONE;
            else
              norm_result<=resize(rshift_even(norm_gamma_product,C_GAMMA_FRAC),64);
              phase<=NORM_SATURATE;
            end if;
          when NORM_SATURATE =>
            norm_output<=sat(norm_result,C_STATE_BITS);
            norm_saturated<=not fits(norm_result,C_STATE_BITS);
            phase<=NORM_WRITE;
          when NORM_WRITE =>
            if G_OPERATION="rmsnorm" then
              results(feature)<=norm_output;
              finished_value:=true;
              saturation_occurred:=norm_saturated;
            end if;
          when KNOT_REQ => if param_req_ready_i='1' then phase<=KNOT_RSP;end if;
          when KNOT_RSP => if G_OPERATION="pwl" and param_rsp_valid_i='1' then
            if param_rsp_i.error='1' or param_rsp_i.tag/=request_reg.tag or not fits(signed(param_rsp_i.data),C_STATE_BITS) then
              status_o<=('0','1','1',ERR_PROTOCOL,command.ctx);phase<=DONE;
            else
              frac:=to_integer(feature_value)-(knot_index-4)*2**C_STATE_FRAC;
              knot_term<=resize(signed(param_rsp_i.data),C_STATE_BITS+1)-resize(first_knot,C_STATE_BITS+1);
              knot_frac<=to_signed(frac,C_STATE_FRAC+2);
              phase<=KNOT_MULTIPLY;
            end if;
          end if;
          when KNOT_MULTIPLY => phase<=KNOT_MULTIPLY_WAIT;
          when KNOT_MULTIPLY_WAIT => phase<=KNOT_ROUND;
          when KNOT_ROUND =>
            knot_value<=resize(first_knot,64)+resize(rshift_even(knot_product,C_STATE_FRAC),64);
            phase<=KNOT_WRITE;
          when KNOT_WRITE =>
            if G_OPERATION="pwl" then
              results(feature)<=sat(knot_value,C_STATE_BITS);finished_value:=true;saturation_occurred:=not fits(knot_value,C_STATE_BITS);
            end if;
          when EMIT => if m_ready_i='1' then
            if output_base+C_LANES<command.features then output_base<=output_base+C_LANES;
            elsif row+1<command.tokens then row<=row+1;input_base<=0;phase<=COLLECT;
            else status_o<=('0','1','0',ERR_NONE,command.ctx);phase<=DONE;end if;
          end if;
          when DONE => if done_ready_i='1' then phase<=IDLE;status_o<=C_STATUS_IDLE;end if;
        end case;
        if finished_value then
          saturation_events_o<=to_unsigned(boolean'pos(saturation_occurred),16);
          if feature+1=command.features then output_base<=0;phase<=EMIT;
          else feature<=feature+1;phase<=VALUE_PREPARE;end if;
        end if;
      end if;
    end if;
  end process;
end architecture;
