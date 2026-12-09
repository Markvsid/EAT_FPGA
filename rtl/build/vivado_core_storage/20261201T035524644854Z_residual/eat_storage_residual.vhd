-- Generated from rtl/top/eat_encoder_core.vhd. Scheduling controls are exposed as live inputs.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.eat_config_pkg.all;
use work.eat_types_pkg.all;
use work.eat_math_pkg.all;
use work.eat_image_pkg.all;
entity eat_storage_residual is
  port (
    clk_i, rst_i, running : in std_logic;
    stage : in encoder_stage_t;
    c_mv : in std_logic;
    c_data : in state_beat_t;
    p_mv : in std_logic;
    p_data : in state_beat_t;
    r_mv : in std_logic;
    r_data : in state_beat_t;
    t_mv : in std_logic;
    t_data : in state_beat_t;
    t_accept : in std_logic;
    t_q : in mem_req_t;
    matrix_cmd : in matrix_cmd_t;
    scalar_o : out std_logic_vector(63 downto 0);
    tokens : in natural range 0 to C_MAX_TOKENS;
    ctx : in context_t;
    feed_a, reader_a_valid, reader_a_ready : in std_logic;
    read_a_token : in natural range 0 to C_MAX_TOKENS-1;
    read_a_feature : in natural range 0 to C_MAX_MATRIX_COLS-1;
    reader_a : out state_beat_t;
    feed_b, reader_b_valid, reader_b_ready : in std_logic;
    read_b_token : in natural range 0 to C_MAX_TOKENS-1;
    read_b_feature : in natural range 0 to C_MAX_MATRIX_COLS-1;
    reader_b : out state_beat_t
  );
end entity;
architecture diagnostic of eat_storage_residual is
  type banked_t is array(natural range <>,natural range <>) of state_t;
  signal x_mem : banked_t(0 to C_LANES-1,0 to 511);
  signal y_mem : banked_t(0 to C_LANES-1,0 to 511);
  function read_beat(memory:banked_t;token,base,features,count:natural;context_value:context_t) return state_beat_t is
    variable beat:state_beat_t;variable address:natural;
  begin
    beat:=C_STATE_BEAT_IDLE;beat.token:=token;beat.feature_base:=base;beat.ctx:=context_value;
    beat.last:=flag(token+1=count and base+C_LANES>=features);
    address:=token*(features/C_LANES)+base/C_LANES;
    for i in 0 to C_LANES-1 loop
      if base+i<features then beat.keep(i):='1';beat.data(i):=memory(i,address);end if;
    end loop;
    return beat;
  end;
begin
  process(clk_i)
    variable address, bank, word_address, plane, token, feature : natural;
    variable data_value : state_t;
  begin
    if rising_edge(clk_i) then
      if rst_i='0' and running='1' then
if (stage=ST_EMBED) and t_mv='1' then
  for lane in 0 to C_LANES-1 loop
    if t_data.keep(lane)='1' then x_mem(lane,t_data.token*(C_WIDTH/C_LANES)+t_data.feature_base/C_LANES)<=t_data.data(lane); end if;
  end loop;
end if;
if stage=ST_POSITION then
if p_mv='1' then for lane in 0 to C_LANES-1 loop if p_data.keep(lane)='1' then x_mem(lane,p_data.token*(C_WIDTH/C_LANES)+p_data.feature_base/C_LANES)<=p_data.data(lane);end if;end loop;end if;
end if;
if stage=ST_RESIDUAL1 or stage=ST_RESIDUAL2 then
if r_mv='1' then for lane in 0 to C_LANES-1 loop if r_data.keep(lane)='1' then x_mem(lane,r_data.token*(C_WIDTH/C_LANES)+r_data.feature_base/C_LANES)<=r_data.data(lane);end if;end loop;end if;
end if;
if stage=ST_GATE then
if c_mv='1' then for lane in 0 to C_LANES-1 loop if c_data.keep(lane)='1' then x_mem(lane,c_data.token*(C_WIDTH/C_LANES)+c_data.feature_base/C_LANES)<=c_data.data(lane);end if;end loop;end if;
end if;
if t_accept='1' and (stage=ST_SCORER) then
  address:=to_integer(t_q.address);bank:=address mod C_LANES;word_address:=address/C_LANES;
  if t_q.write_enable='0' and address<matrix_cmd.rows*matrix_cmd.reduction then
    data_value:=x_mem(bank,word_address);
    scalar_o<=std_logic_vector(resize(data_value,64));
  end if;
end if;
if feed_a='1' and (reader_a_valid='0' or reader_a_ready='1') and (stage/=ST_PWL and stage/=ST_POOL) then
  reader_a<=read_beat(x_mem,read_a_token,read_a_feature,128,tokens,ctx);
end if;
if (stage=ST_PROJECTION or stage=ST_FFN2) and t_mv='1' then
  for lane in 0 to C_LANES-1 loop
    if t_data.keep(lane)='1' then y_mem(lane,t_data.token*(C_WIDTH/C_LANES)+t_data.feature_base/C_LANES)<=t_data.data(lane); end if;
  end loop;
end if;
if feed_b='1' and (reader_b_valid='0' or reader_b_ready='1') then
  reader_b<=read_beat(y_mem,read_b_token,read_b_feature,128,tokens,ctx);
end if;
      end if;
    end if;
  end process;
end architecture;
