-- Generated from rtl/top/eat_encoder_core.vhd. Scheduling controls are exposed as live inputs.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.eat_config_pkg.all;
use work.eat_types_pkg.all;
use work.eat_math_pkg.all;
use work.eat_image_pkg.all;
entity eat_storage_qkv_lane0 is
  port (
    clk_i, rst_i, running : in std_logic;
    stage : in encoder_stage_t;
    t_mv : in std_logic;
    t_data : in state_beat_t;
    tokens : in natural range 0 to C_MAX_TOKENS;
    a_accept : in std_logic;
    a_q : in mem_req_t;
    qkv_read_data : out state_t
  );
end entity;
architecture diagnostic of eat_storage_qkv_lane0 is
  type banked_t is array(natural range <>,natural range <>) of state_t;
  signal qkv_mem : banked_t(0 to C_LANES-1,0 to 1535);
begin
  process(clk_i)
    variable address, bank, word_address, plane, token, feature : natural;
    variable data_value : state_t;
    variable stream_value : state_beat_t;
  begin
    if rising_edge(clk_i) then
      if rst_i='0' and running='1' then
if (stage=ST_QKV) and t_mv='1' then
  for lane in 0 to 0 loop
    if t_data.keep(lane)='1' then qkv_mem(lane,t_data.token*(3*C_WIDTH/C_LANES)+t_data.feature_base/C_LANES)<=t_data.data(lane); end if;
  end loop;
end if;
if a_accept='1' and stage=ST_ATTENTION then
  address:=to_integer(a_q.address);plane:=address/(C_MAX_TOKENS*C_WIDTH);token:=(address mod (C_MAX_TOKENS*C_WIDTH))/C_WIDTH;feature:=address mod C_WIDTH;
  if plane<=2 and token<tokens and a_q.write_enable='0' and feature mod C_LANES=0 then qkv_read_data<=qkv_mem(feature mod C_LANES,token*(3*C_WIDTH/C_LANES)+(plane*C_WIDTH+feature)/C_LANES); end if;
end if;
      end if;
    end if;
  end process;
end architecture;
