-- Functional VHDL-2008; synchronous reset.
-- Streaming form of eat_image_pkg.valid_profile for a profile delivered in
-- word order 0..C_IMAGE_PROFILE_WORDS-1. A word is checked in the cycle
-- word_valid_i presents it, and ok_o covers it from the next cycle; callers
-- drive the word from registers. Only the words later rules depend on are
-- kept. Checking stops at the first failed rule, as valid_profile returns
-- early, so depth/mode products are only formed once the mode rule has
-- bounded them.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

package eat_profile_checker_pkg is
  -- Region counts (profile words 16..24), clipped to 2**30 as eat_image_pkg.number.
  type profile_counts_t is array(0 to 8) of natural range 0 to 2**30;
end package;

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.eat_config_pkg.all;
use work.eat_types_pkg.all;
use work.eat_math_pkg.all;
use work.eat_image_pkg.all;

entity eat_profile_checker is
  port (
    clk_i : in std_logic;
    rst_i : in std_logic;
    -- Restarts the check; the next word must be word 0.
    start_i : in std_logic;
    word_valid_i : in std_logic;
    word_index_i : in natural range 0 to C_IMAGE_PROFILE_WORDS-1;
    word_i : in signed(63 downto 0);
    -- Must be stable from start_i until the identity words are checked.
    identity_i : in identity_t;
    -- valid_profile(words so far, identity_i), clipped region counts and
    -- the workload and mode words.
    ok_o : out boolean;
    workload_o : out natural range 0 to 2**30;
    mode_o : out natural range 0 to 2**30;
    counts_o : out profile_counts_t
  );
end entity;

architecture rtl of eat_profile_checker is
  function word_number(v:signed) return natural is
  begin
    if v<0 or v>2**30 then return 2**30;else return to_integer(v);end if;
  end function;
  type slot_numbers_t is array(0 to 2) of natural range 0 to 2**30;
  -- Slot rules are spread over a slot's five words: counters replace the
  -- index division, the spans are registered when a slot's third word
  -- arrives, the range comparisons for both legal widths (4 and 8 bits) when
  -- its fourth arrives, and the fifth word (the width) only selects a result.
  function slot_rows(slot,classes:natural) return natural is
  begin
    if slot=17 then return 1;elsif slot>=18 then return classes;
    elsif slot>=1 and (slot-1) mod 4=0 then return 384;
    elsif slot>=1 and (slot-1) mod 4=2 then return 256;end if;
    return 128;
  end function;
  function slot_columns(slot:natural;speech:boolean) return natural is
  begin
    if slot=0 then if speech then return 80;end if;return 36;
    elsif slot<17 and (slot-1) mod 4=3 then return 256;end if;
    return 128;
  end function;
  signal profile_ok : boolean := false;
  signal profile_workload,profile_mode,profile_depth : natural range 0 to 2**30 := 0;
  signal profile_speech : boolean := false;
  signal profile_word11 : signed(63 downto 0) := (others=>'0');
  signal profile_counts : profile_counts_t := (others=>0);
  signal slot_index : natural range 0 to 19 := 0;
  signal slot_part : natural range 0 to 4 := 0;
  signal slot_numbers : slot_numbers_t := (others=>0);
  signal slot_nonzero,slot_scale_ok,slot_fail4,slot_fail8 : boolean := false;
  signal slot_rows_reg : natural range 0 to 384 := 0;
  signal slot_span4,slot_span8 : natural range 0 to 2**16 := 0;
begin
  ok_o<=profile_ok;workload_o<=profile_workload;mode_o<=profile_mode;counts_o<=profile_counts;
  process(clk_i)
    variable ok : boolean;
    variable v : signed(63 downto 0);
    variable i,nv,classes,slot,part,bits,n,k : natural;
  begin
    if rising_edge(clk_i) then
      if rst_i='1' then
        profile_ok<=false;
      elsif start_i='1' then
        profile_ok<=true;slot_index<=0;slot_part<=0;
      else
        if word_valid_i='1' then
          i:=word_index_i;v:=word_i;nv:=word_number(v);ok:=true;
          classes:=6;if profile_speech then classes:=35;end if;
          if profile_ok then
            case i is
              when 0 => ok:=unsigned(v)=resize(C_IMAGE_MAGIC,64);
              when 1 => ok:=v=131072;
              when 2 => ok:=v=2;
              when 3 => ok:=nv<=1;profile_workload<=nv;profile_speech<=v=1;
              when 4 => ok:=nv<=2;profile_mode<=nv;
              when 5 => profile_depth<=nv;
              when 6 => ok:=v=32;
              when 7 => ok:=v=128;
              when 8 => ok:=v=4;
              when 9 => ok:=v=256;
              when 10 => ok:=nv=classes;
              when 11 => profile_word11<=v;
              when 12 =>
                if profile_mode=0 then ok:=profile_depth=4 and profile_word11=8 and v=0;
                elsif profile_mode=1 then ok:=profile_depth=4 and profile_word11=6 and v=1;
                else ok:=profile_depth=2 and profile_word11=4 and v=1;end if;
              when 13 => ok:=v=4;
              when 14 => ok:=nv<=16;
              when 15 => ok:=v=185364;
              when 16 to 24 =>
                ok:=nv<=region_words(constant_kind_t'val(i-16));profile_counts(i-16)<=nv;
                if i=19 then ok:=ok and nv=(profile_depth*2+1)*128;
                elsif i=20 then ok:=ok and v=4096;
                elsif i=22 then ok:=ok and v=4097;
                elsif i=23 then ok:=ok and v=1024;
                elsif i=24 then ok:=ok and v=9;end if;
              when 25 to 31 | 52 to 63 => ok:=v=0;
              when 32 to 39 =>
                ok:=shift_right(unsigned(v),32)=0 and std_logic_vector(v(31 downto 0))=identity_i(32*(i-32)+31 downto 32*(i-32));
              when 40 to 51 =>
                if i-40<profile_depth*3 then ok:=nv<=16;else ok:=v=0;end if;
              when others =>
                slot:=slot_index;part:=slot_part;
                if part=0 then slot_nonzero<=v/=0;else slot_nonzero<=slot_nonzero or v/=0;end if;
                if part<3 then slot_numbers(part)<=nv;end if;
                if part=2 then
                  n:=slot_rows(slot,classes);k:=slot_columns(slot,profile_speech);
                  slot_rows_reg<=n;slot_span4<=(n*k*4+63)/64;slot_span8<=(n*k*8+63)/64;
                elsif part=3 then
                  slot_scale_ok<=fits(v,8) and v>=-50 and v<=50;
                  slot_fail4<=slot_numbers(0)>profile_counts(0) or slot_numbers(0)+slot_span4>profile_counts(0) or
                              slot_numbers(1)>profile_counts(1) or slot_numbers(1)+slot_rows_reg>profile_counts(1) or
                              slot_numbers(2)>profile_counts(2) or slot_numbers(2)+slot_rows_reg>profile_counts(2);
                  slot_fail8<=slot_numbers(0)>profile_counts(0) or slot_numbers(0)+slot_span8>profile_counts(0) or
                              slot_numbers(1)>profile_counts(1) or slot_numbers(1)+slot_rows_reg>profile_counts(1) or
                              slot_numbers(2)>profile_counts(2) or slot_numbers(2)+slot_rows_reg>profile_counts(2);
                elsif part=4 then
                  bits:=nv;
                  if bits=0 then
                    ok:=not slot_nonzero;
                    if slot=0 or (slot>=1 and slot<=profile_depth*4) or (slot=17 and profile_mode/=0) or
                       (slot=18 and profile_mode/=2) or (slot=19 and profile_mode=2) then ok:=false;end if;
                  elsif bits/=4 and bits/=8 then ok:=false;
                  elsif not slot_scale_ok then ok:=false;
                  elsif bits=4 then ok:=not slot_fail4;
                  else ok:=not slot_fail8;end if;
                end if;
                if part=4 then slot_part<=0;if slot<19 then slot_index<=slot+1;end if;else slot_part<=part+1;end if;
            end case;
            profile_ok<=ok;
          end if;
        end if;
      end if;
    end if;
  end process;
end architecture;
