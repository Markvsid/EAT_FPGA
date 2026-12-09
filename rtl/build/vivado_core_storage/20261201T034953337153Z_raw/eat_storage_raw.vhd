-- Generated from rtl/top/eat_encoder_core.vhd. Scheduling controls are exposed as live inputs.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.eat_config_pkg.all;
use work.eat_types_pkg.all;
use work.eat_math_pkg.all;
use work.eat_image_pkg.all;
entity eat_storage_raw is
  port (
    clk_i, rst_i, running : in std_logic;
    stage : in encoder_stage_t;
    t_accept : in std_logic;
    t_q : in mem_req_t;
    matrix_cmd : in matrix_cmd_t;
    scalar_o : out std_logic_vector(63 downto 0);
    raw_accept : in std_logic;
    raw_word : in natural range 0 to 319;
    mem_rsp_i : in mem_rsp_t;
    profile_data : in profile_t
  );
end entity;
architecture diagnostic of eat_storage_raw is
  type banked_t is array(natural range <>,natural range <>) of state_t;
  signal raw_mem : banked_t(0 to C_LANES-1,0 to 319);
begin
  process(clk_i)
    variable address, bank, word_address, plane, token, feature : natural;
    variable data_value : state_t;
  begin
    if rising_edge(clk_i) then
      if rst_i='0' and running='1' then
if raw_accept='1' and mem_rsp_i.error='0' and mem_rsp_i.tag=raw_word then
              for lane in 0 to C_LANES-1 loop raw_mem(lane,raw_word)<=shift_left(resize(signed(mem_rsp_i.data(8*lane+7 downto 8*lane)),C_STATE_BITS),number(profile_data,14));end loop;
end if;
if t_accept='1' and (stage=ST_EMBED) then
  address:=to_integer(t_q.address);bank:=address mod C_LANES;word_address:=address/C_LANES;
  if t_q.write_enable='0' and address<matrix_cmd.rows*matrix_cmd.reduction then
    data_value:=raw_mem(bank,word_address);
    scalar_o<=std_logic_vector(resize(data_value,64));
  end if;
end if;
      end if;
    end if;
  end process;
end architecture;
