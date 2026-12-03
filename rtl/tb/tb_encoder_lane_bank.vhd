library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.env.all;
use work.eat_config_pkg.all;
use work.eat_types_pkg.all;

entity tb_encoder_lane_bank is
  generic (
    G_WORDS : positive := 320;
    G_WIDE_READ : boolean := false
  );
end entity;

architecture test of tb_encoder_lane_bank is
  signal clk : std_logic := '0';
  signal rst,we,re,wide : std_logic := '0';
  signal wr : natural range 0 to G_WORDS-1 := 0;
  signal rd : natural range 0 to G_WORDS*C_LANES-1 := 0;
  signal keep : std_logic_vector(C_LANES-1 downto 0) := (others=>'0');
  signal data,q_wide : state_vec_t(0 to C_LANES-1);
  signal q : state_t;
  signal paired_wide : state_vec_t(0 to C_LANES-1);
  signal paired_scalar : state_t;
  constant PAIR_OFFSET : integer := 1000000;
begin
  clk<=not clk after 5 ns;
  dut:entity work.eat_encoder_lane_bank(rtl) generic map(G_WORDS=>G_WORDS,G_WIDE_READ=>G_WIDE_READ) port map(
    clk_i=>clk,rst_i=>rst,write_enable_i=>we,write_word_i=>wr,write_keep_i=>keep,write_data_i=>data,
    read_enable_i=>re,read_address_i=>rd,read_wide_i=>wide,scalar_data_o=>q,wide_data_o=>q_wide);

  residual_pair:if G_WIDE_READ generate
    signal pair_data : state_vec_t(0 to C_LANES-1);
    signal pair_read : natural range 0 to G_WORDS*C_LANES-1;
  begin
    lane_data:for lane in 0 to C_LANES-1 generate
      pair_data(lane)<=data(lane)+PAIR_OFFSET;
    end generate;
    pair_read<=(G_WORDS-1-rd/C_LANES)*C_LANES+rd mod C_LANES;
    partner:entity work.eat_encoder_lane_bank(rtl) generic map(G_WORDS=>G_WORDS,G_WIDE_READ=>true) port map(
      clk_i=>clk,rst_i=>rst,write_enable_i=>we,write_word_i=>G_WORDS-1-wr,
      write_keep_i=>keep,write_data_i=>pair_data,read_enable_i=>re,read_address_i=>pair_read,
      read_wide_i=>wide,scalar_data_o=>paired_scalar,wide_data_o=>paired_wide);
  end generate;

  process
    procedure tick is
    begin
      wait until rising_edge(clk);
      wait for 1 ns;
    end procedure;

    procedure write_row(word : natural; base : integer; mask : std_logic_vector(C_LANES-1 downto 0)) is
    begin
      wr<=word;keep<=mask;we<='1';
      for lane in 0 to C_LANES-1 loop data(lane)<=to_signed(base+lane,C_STATE_BITS);end loop;
    end procedure;

    procedure read_lane(word,lane : natural; expected : integer) is
    begin
      re<='1';wide<='0';rd<=word*C_LANES+lane;
      tick;
      assert q=to_signed(expected,C_STATE_BITS)
        report "Scalar mismatch at word " & natural'image(word) & " lane " & natural'image(lane)
        severity failure;
      if G_WIDE_READ then
        assert paired_scalar=to_signed(expected+PAIR_OFFSET,C_STATE_BITS)
          report "Parallel bank scalar mismatch" severity failure;
      end if;
    end procedure;

    procedure read_row(word : natural) is
    begin
      re<='1';wide<='1';rd<=word*C_LANES;
      tick;
    end procedure;

    procedure check_row(base : integer) is
    begin
      for lane in 0 to C_LANES-1 loop
        assert q_wide(lane)=to_signed(base+lane,C_STATE_BITS)
          report "Wide data mismatch at lane " & natural'image(lane) severity failure;
        assert paired_wide(lane)=to_signed(base+lane+PAIR_OFFSET,C_STATE_BITS)
          report "Parallel residual bank mismatch at lane " & natural'image(lane) severity failure;
      end loop;
    end procedure;
  begin
    rst<='1';tick;rst<='0';
    -- Fill every row uniquely. Read discontinuous and reversed lane/address
    -- pairs to expose address truncation, aliases, or stale lane selection.
    for word in 0 to G_WORDS-1 loop write_row(word,16*word-5000,x"ff");tick;end loop;
    we<='0';
    for word in G_WORDS-1 downto 0 loop
      for lane in C_LANES-1 downto 0 loop
        read_lane(word,lane,16*word-5000+lane);
      end loop;
    end loop;

    write_row(0,700,x"81");
    read_lane(0,0,-5000);
    we<='0';
    read_lane(0,0,700);
    read_lane(0,7,707);
    read_lane(0,1,-4999);
    write_row(1,800,x"ff");
    read_lane(G_WORDS-1,7,16*(G_WORDS-1)-4993);
    re<='0';rd<=0;write_row(G_WORDS-1,900,x"ff");tick;
    assert q=to_signed(16*(G_WORDS-1)-4993,C_STATE_BITS) severity failure;
    we<='0';tick;
    assert q=to_signed(16*(G_WORDS-1)-4993,C_STATE_BITS) severity failure;

    rst<='1';write_row(1,1000,x"ff");re<='1';tick;
    assert q=to_signed(16*(G_WORDS-1)-4993,C_STATE_BITS) severity failure;
    rst<='0';we<='0';
    read_lane(1,3,803);
    read_lane(G_WORDS-1,7,907);
    if G_WIDE_READ then
      write_row(1,1100,x"ff");
      read_row(1);check_row(800);
      we<='0';
      read_row(1);check_row(1100);
      re<='0';write_row(1,1200,x"81");tick;
      check_row(1100);
      we<='0';
      read_row(1);
      assert q_wide(0)=to_signed(1200,C_STATE_BITS) and q_wide(7)=to_signed(1207,C_STATE_BITS) and
             q_wide(2)=to_signed(1102,C_STATE_BITS) severity failure;
      read_lane(G_WORDS-1,7,907);
      assert q_wide(2)=to_signed(1102,C_STATE_BITS) severity failure;
      read_row(G_WORDS-1);check_row(900);
    end if;
    report "ENCODER_LANE_BANK_PASS words=" & positive'image(G_WORDS) & " wide=" & boolean'image(G_WIDE_READ);
    stop;
    wait;
  end process;

  process
  begin
    wait for 1 ms;
    assert false report "Encoder lane bank test timed out" severity failure;
  end process;
end architecture;
