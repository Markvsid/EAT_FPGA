library ieee;
use ieee.std_logic_1164.all;
use work.eat_config_pkg.all;
use work.eat_types_pkg.all;

entity eat_attention_result_bank is
  port (
    clk_i : in std_logic;
    rst_i : in std_logic;
    write_enable_i : in std_logic;
    write_beat_i : in state_beat_t;
    read_enable_i : in std_logic;
    read_address_i : in natural range 0 to C_MAX_TOKENS*C_WIDTH-1;
    read_data_o : out state_t
  );
end entity;

architecture rtl of eat_attention_result_bank is
  constant WORDS_PER_TOKEN : positive := C_WIDTH/C_LANES;
  constant DEPTH : positive := C_MAX_TOKENS*WORDS_PER_TOKEN;
  type lane_memory_t is array(0 to DEPTH-1) of state_t;
  signal read_values : state_vec_t(0 to C_LANES-1);
  signal selected_lane : natural range 0 to C_LANES-1 := 0;
  signal read_lane : natural range 0 to C_LANES-1;
  signal read_word : natural range 0 to DEPTH-1;
  signal write_word : natural;
  attribute ram_style : string;
begin
  read_lane <= read_address_i mod C_LANES;
  read_word <= read_address_i/C_LANES;
  write_word <= write_beat_i.token*WORDS_PER_TOKEN + write_beat_i.feature_base/C_LANES;
  read_data_o <= read_values(selected_lane);

  process(clk_i)
  begin
    if rising_edge(clk_i) then
      if rst_i='0' and read_enable_i='1' then
        selected_lane <= read_lane;
      end if;
    end if;
  end process;

  banks:for lane in 0 to C_LANES-1 generate
    signal memory : lane_memory_t;
    attribute ram_style of memory : signal is "block";
  begin
    process(clk_i)
    begin
      if rising_edge(clk_i) then
        if rst_i='0' and write_enable_i='1' and write_beat_i.keep(lane)='1' then
          memory(write_word) <= write_beat_i.data(lane);
        end if;
      end if;
    end process;

    -- The read register samples the old word on a same-edge write collision.
    -- Reset inhibits both ports and never clears the stored words.
    process(clk_i)
    begin
      if rising_edge(clk_i) then
        if rst_i='0' and read_enable_i='1' and read_lane=lane then
          read_values(lane) <= memory(read_word);
        end if;
      end if;
    end process;
  end generate;
end architecture;
