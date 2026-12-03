library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.env.all;
use work.eat_config_pkg.all;
use work.eat_types_pkg.all;

entity tb_attention_result_bank is end entity;

architecture test of tb_attention_result_bank is
  signal clk : std_logic := '0';
  signal rst, write_enable, read_enable : std_logic := '0';
  signal write_beat : state_beat_t := C_STATE_BEAT_IDLE;
  signal read_address : natural range 0 to C_MAX_TOKENS*C_WIDTH-1 := 0;
  signal read_data : state_t;
begin
  clk <= not clk after 5 ns;
  dut:entity work.eat_attention_result_bank(rtl) port map(
    clk_i=>clk,rst_i=>rst,write_enable_i=>write_enable,write_beat_i=>write_beat,
    read_enable_i=>read_enable,read_address_i=>read_address,read_data_o=>read_data);

  process
    procedure tick is
    begin
      wait until rising_edge(clk);
      wait for 1 ns;
    end procedure;

    procedure write_at(token, feature : natural; base : integer;
                       mask : std_logic_vector(C_LANES-1 downto 0)) is
      variable beat : state_beat_t := C_STATE_BEAT_IDLE;
    begin
      beat.token := token;
      beat.feature_base := feature;
      beat.keep := mask;
      for lane in 0 to C_LANES-1 loop
        beat.data(lane) := to_signed(base+lane,C_STATE_BITS);
      end loop;
      write_beat <= beat;
      write_enable <= '1';
    end procedure;

    procedure read_at(address : natural; expected : integer) is
    begin
      read_enable <= '1';
      read_address <= address;
      tick;
      assert read_data=to_signed(expected,C_STATE_BITS)
        report "Wrong data after one accepted read edge at address " & natural'image(address)
        severity failure;
    end procedure;

    constant LAST_BEAT : natural := C_MAX_TOKENS*C_WIDTH-C_LANES;
  begin
    rst <= '1';
    tick;
    rst <= '0';
    write_at(0,0,-100,x"ff");
    tick;
    write_at(0,C_WIDTH-C_LANES,100,x"ff");
    tick;
    write_at(1,0,200,x"ff");
    tick;
    write_at(C_MAX_TOKENS-1,C_WIDTH-C_LANES,300,x"ff");
    tick;
    write_enable <= '0';
    for lane in 0 to C_LANES-1 loop
      read_at(lane,-100+lane);
      read_at(C_WIDTH-C_LANES+lane,100+lane);
      read_at(C_WIDTH+lane,200+lane);
      read_at(LAST_BEAT+lane,300+lane);
    end loop;

    -- Same-edge collision returns the old selected lane. The next read
    -- sees the masked update. Other lanes in that word retain their data.
    write_at(0,0,500,x"81");
    read_at(0,-100);
    write_enable <= '0';
    read_at(0,500);
    read_at(C_LANES-1,507);
    read_at(3,-97);

    -- Different-address read/write can proceed concurrently.
    write_at(0,0,600,x"08");
    read_at(LAST_BEAT,300);
    write_enable <= '0';
    read_at(3,603);

    -- While the core holds its response, unrelated input/address changes
    -- and a write to the held location cannot change the registered read.
    read_enable <= '0';
    read_address <= LAST_BEAT;
    write_at(0,0,700,x"08");
    tick;
    assert read_data=to_signed(603,C_STATE_BITS) severity failure;
    write_enable <= '0';
    tick;
    assert read_data=to_signed(603,C_STATE_BITS) severity failure;
    read_at(3,703);

    rst <= '1';
    write_at(0,0,900,x"ff");
    read_address <= LAST_BEAT;
    tick;
    assert read_data=to_signed(703,C_STATE_BITS) severity failure;
    rst <= '0';
    write_enable <= '0';
    read_at(3,703);
    read_at(0,500);
    read_at(LAST_BEAT+C_LANES-1,307);
    report "ATTENTION_RESULT_BANK_PASS";
    stop;
    wait;
  end process;

  process
  begin
    wait for 2 us;
    assert false report "Attention result bank test timed out" severity failure;
  end process;
end architecture;
