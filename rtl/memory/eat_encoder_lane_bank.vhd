library ieee;
use ieee.std_logic_1164.all;
use work.eat_config_pkg.all;
use work.eat_types_pkg.all;

entity eat_encoder_lane_bank is
  generic (
    G_WORDS : positive := 512;
    G_WIDE_READ : boolean := false
  );
  port (
    clk_i : in std_logic;
    rst_i : in std_logic;
    write_enable_i : in std_logic;
    write_word_i : in natural range 0 to G_WORDS-1;
    write_keep_i : in std_logic_vector(C_LANES-1 downto 0);
    write_data_i : in state_vec_t(0 to C_LANES-1);
    read_enable_i : in std_logic;
    read_address_i : in natural range 0 to G_WORDS*C_LANES-1;
    read_wide_i : in std_logic;
    scalar_data_o : out state_t;
    wide_data_o : out state_vec_t(0 to C_LANES-1)
  );
end entity;

architecture rtl of eat_encoder_lane_bank is
  type lane_memory_t is array(0 to G_WORDS-1) of state_t;
  signal read_values : state_vec_t(0 to C_LANES-1);
  signal read_lane, selected_lane : natural range 0 to C_LANES-1 := 0;
  signal read_word : natural range 0 to G_WORDS-1;
  attribute ram_style : string;
begin
  read_lane <= read_address_i mod C_LANES;
  read_word <= read_address_i/C_LANES;
  scalar_data_o <= read_values(selected_lane);
  wide_data_o <= read_values when G_WIDE_READ else (others=>(others=>'0'));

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
        if rst_i='0' and write_enable_i='1' and write_keep_i(lane)='1' then
          memory(write_word_i) <= write_data_i(lane);
        end if;
      end if;
    end process;

    -- One read address per edge. In wide mode all lanes sample the same row.
    -- A simultaneous write still returns the old word on a same-row read.
    process(clk_i)
    begin
      if rising_edge(clk_i) then
        if rst_i='0' and read_enable_i='1' and
           (read_lane=lane or (G_WIDE_READ and read_wide_i='1')) then
          read_values(lane) <= memory(read_word);
        end if;
      end if;
    end process;
  end generate;
end architecture;
