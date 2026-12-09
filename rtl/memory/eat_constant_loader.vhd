-- Functional VHDL-2008; synchronous reset and accepted-transfer state updates.
-- Range-check 64-bit containers, populate banks, attach host-verified identity; no SHA engine.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.eat_config_pkg.all;
use work.eat_types_pkg.all;
use work.eat_math_pkg.all;
use work.eat_image_pkg.all;

entity eat_constant_loader is
  generic (
    G_ALLOW_STUB_SIM : boolean := false
  );
  port (
    clk_i : in std_logic;
    rst_i : in std_logic;
    cmd_valid_i : in std_logic;
    cmd_ready_o : out std_logic;
    cmd_i : in transfer_cmd_t;
    done_valid_o : out std_logic;
    done_ready_i : in std_logic;
    status_o : out status_t;
    s_valid_i : in std_logic;
    s_ready_o : out std_logic;
    s_data_i : in std_logic_vector(63 downto 0);
    s_keep_i : in std_logic_vector(7 downto 0);
    s_last_i : in std_logic;
    identity_i : in identity_t;
    arm_valid_i : in std_logic;
    arm_ready_o : out std_logic;
    arm_bank_i : in bank_id_t;
    arm_identity_i : in identity_t;
    identity_bank_i : in bank_id_t;
    loaded_identity_o : out identity_t;
    bank_valid_o : out std_logic_vector(C_MODEL_BANKS-1 downto 0);
    mem_req_valid_o : out std_logic;
    mem_req_ready_i : in std_logic;
    mem_req_o : out mem_req_t;
    mem_rsp_valid_i : in std_logic;
    mem_rsp_ready_o : out std_logic;
    mem_rsp_i : in mem_rsp_t
  );
end entity;

architecture rtl of eat_constant_loader is
  type phase_t is (IDLE,ACCEPT_WORD,WRITE_REQ,WRITE_RSP,DONE);
  signal phase : phase_t := IDLE;
  type identities_t is array(0 to C_MODEL_BANKS-1) of identity_t;
  type contexts_t is array(0 to C_MODEL_BANKS-1) of context_t;
  type counts_t is array(constant_kind_t) of natural range 0 to C_IMAGE_BANK_WORDS;
  type bank_counts_t is array(0 to C_MODEL_BANKS-1) of counts_t;
  signal identities : identities_t := (others=>(others=>'0'));
  signal contexts : contexts_t := (others=>C_CONTEXT_IDLE);
  signal expected,progress : bank_counts_t := (others=>(others=>0));
  signal valid_banks,profile_ready : std_logic_vector(C_MODEL_BANKS-1 downto 0) := (others=>'0');
  -- The profile is checked word by word, one cycle after each word is
  -- accepted, with the same rules as eat_image_pkg.valid_profile. Only the
  -- words later rules depend on are kept. Checking stops at the first failed
  -- rule, as valid_profile returns early, so depth/mode products are only
  -- formed once the mode rule has bounded them.
  function word_number(v:signed) return natural is
  begin
    if v<0 or v>2**30 then return 2**30;else return to_integer(v);end if;
  end function;
  type profile_counts_t is array(0 to 8) of natural range 0 to 2**30;
  type slot_numbers_t is array(0 to 2) of natural range 0 to 2**30;
  -- Slot rules are spread over a slot's five words: counters replace the
  -- index division, and when the slot's fourth word arrives the range
  -- comparisons for both legal widths (4 and 8 bits) are registered, so the
  -- fifth word (the width) only selects a result.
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
  signal check_pending,profile_ok : boolean := false;
  signal check_index : natural range 0 to C_IMAGE_PROFILE_WORDS-1 := 0;
  signal check_value : signed(63 downto 0) := (others=>'0');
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
  signal command : transfer_cmd_t := C_TRANSFER_CMD_IDLE;
  signal transfer_identity : identity_t := (others=>'0');
  signal index : natural range 0 to C_IMAGE_BANK_WORDS-1 := 0;
  signal words : natural range 0 to C_IMAGE_BANK_WORDS := 0;
  signal write_data : std_logic_vector(63 downto 0);

begin
  cmd_ready_o<=flag(phase=IDLE) and not rst_i;
  arm_ready_o<=flag(phase=IDLE) and not cmd_valid_i and not rst_i;
  done_valid_o<=flag(phase=DONE) and not rst_i;s_ready_o<=flag(phase=ACCEPT_WORD) and not rst_i;
  mem_req_valid_o<=flag(phase=WRITE_REQ) and not rst_i;mem_rsp_ready_o<=flag(phase=WRITE_RSP) and not rst_i;
  bank_valid_o<=valid_banks;
  loaded_identity_o<=identities(to_integer(identity_bank_i)) when to_integer(identity_bank_i)<C_MODEL_BANKS else (others=>'0');
  process(all)
    variable request:mem_req_t;variable offset:mem_addr_t;
  begin
    request:=C_MEM_REQ_IDLE;offset:=command.address+index;
    if to_integer(command.ctx.model_bank)<C_MODEL_BANKS and to_integer(offset)<region_words(command.constant_kind) then
      request.address:=image_address(command.constant_kind,command.ctx.model_bank,offset);
    end if;
    request.write_data:=write_data;request.write_strobe:=x"ff";request.write_enable:='1';mem_req_o<=request;
  end process;
  process(clk_i)
    variable bank,count,offset : natural;
    variable ready : boolean;
    variable ok : boolean;
    variable v : signed(63 downto 0);
    variable i,nv,classes,slot,part,bits,n,k,span : natural;
  begin
    if rising_edge(clk_i) then
      if rst_i='1' then
        phase<=IDLE;status_o<=C_STATUS_IDLE;valid_banks<=(others=>'0');profile_ready<=(others=>'0');
        expected<=(others=>(others=>0));progress<=(others=>(others=>0));identities<=(others=>(others=>'0'));
        check_pending<=false;
      else
        if check_pending then
          check_pending<=false;
          i:=check_index;v:=check_value;nv:=word_number(v);ok:=true;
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
                ok:=shift_right(unsigned(v),32)=0 and std_logic_vector(v(31 downto 0))=transfer_identity(32*(i-32)+31 downto 32*(i-32));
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
        case phase is
          when IDLE =>
            if cmd_valid_i='1' then
              command<=cmd_i;transfer_identity<=identity_i;index<=0;status_o<=('1','0','0',ERR_NONE,cmd_i.ctx);
              bank:=to_integer(cmd_i.ctx.model_bank);
              if bank>=C_MODEL_BANKS or cmd_i.kind/=TRANSFER_CONSTANTS or cmd_i.bytes=0 or cmd_i.bytes>region_words(cmd_i.constant_kind)*8 or cmd_i.bytes(2 downto 0)/="000" then
                status_o<=('0','1','1',ERR_LOAD_RANGE,cmd_i.ctx);phase<=DONE;
              else
                valid_banks(bank)<='0';count:=to_integer(shift_right(cmd_i.bytes,3));words<=count;offset:=to_integer(cmd_i.address);
                if cmd_i.constant_kind=CONST_PROFILE then
                  profile_ready(bank)<='0';expected(bank)<=(others=>0);progress(bank)<=(others=>0);identities(bank)<=identity_i;contexts(bank)<=cmd_i.ctx;
                  if offset/=0 or count/=C_IMAGE_PROFILE_WORDS then status_o<=('0','1','1',ERR_LOAD_RANGE,cmd_i.ctx);phase<=DONE;
                  else profile_ok<=true;slot_index<=0;slot_part<=0;phase<=ACCEPT_WORD;end if;
                elsif profile_ready(bank)='0' or identity_i/=identities(bank) or cmd_i.ctx.mode/=contexts(bank).mode or cmd_i.ctx.workload/=contexts(bank).workload then
                  status_o<=('0','1','1',ERR_IDENTITY,cmd_i.ctx);profile_ready(bank)<='0';phase<=DONE;
                elsif offset/=progress(bank)(cmd_i.constant_kind) or offset+count>expected(bank)(cmd_i.constant_kind) then
                  status_o<=('0','1','1',ERR_LOAD_RANGE,cmd_i.ctx);profile_ready(bank)<='0';phase<=DONE;
                else phase<=ACCEPT_WORD;end if;
              end if;
            elsif arm_valid_i='1' then
              bank:=to_integer(arm_bank_i);
              status_o<=C_STATUS_IDLE;status_o.done<='1';phase<=DONE;
              if bank>=C_MODEL_BANKS then status_o.error<='1';status_o.code<=ERR_IDENTITY;
              else
                ready:=profile_ready(bank)='1' and identities(bank)=arm_identity_i;
                for kind in constant_kind_t loop if expected(bank)(kind)/=progress(bank)(kind) then ready:=false;end if;end loop;
                status_o.ctx<=contexts(bank);
                if ready then valid_banks(bank)<='1';else valid_banks(bank)<='0';status_o.error<='1';status_o.code<=ERR_IDENTITY;end if;
              end if;
            end if;
          when ACCEPT_WORD => if s_valid_i='1' then
            bank:=to_integer(command.ctx.model_bank);
            if s_keep_i/=x"ff" or s_last_i/=flag(index+1=words) then
              status_o<=('0','1','1',ERR_FRAME,command.ctx);profile_ready(bank)<='0';phase<=DONE;
            elsif not valid_constant(command.constant_kind,signed(s_data_i)) then
              status_o<=('0','1','1',ERR_LOAD_RANGE,command.ctx);profile_ready(bank)<='0';phase<=DONE;
            else
              write_data<=s_data_i;
              if command.constant_kind=CONST_PROFILE then check_pending<=true;check_index<=index;check_value<=signed(s_data_i);end if;
              phase<=WRITE_REQ;
            end if;
          end if;
          when WRITE_REQ => if mem_req_ready_i='1' then phase<=WRITE_RSP;end if;
          when WRITE_RSP => if mem_rsp_valid_i='1' then
            bank:=to_integer(command.ctx.model_bank);
            if mem_rsp_i.error='1' or mem_rsp_i.tag/=0 then status_o<=('0','1','1',ERR_PROTOCOL,command.ctx);profile_ready(bank)<='0';phase<=DONE;
            elsif index+1=words then
              if command.constant_kind=CONST_PROFILE then
                if not profile_ok or profile_workload/=workload_t'pos(command.ctx.workload) or profile_mode/=mode_t'pos(command.ctx.mode) then
                  status_o<=('0','1','1',ERR_PROTOCOL,command.ctx);profile_ready(bank)<='0';
                else
                  for kind in constant_kind_t loop
                    if kind=CONST_PROFILE then expected(bank)(kind)<=C_IMAGE_PROFILE_WORDS;progress(bank)(kind)<=C_IMAGE_PROFILE_WORDS;
                    else expected(bank)(kind)<=profile_counts(constant_kind_t'pos(kind));end if;
                  end loop;
                  profile_ready(bank)<='1';status_o<=('0','1','0',ERR_NONE,command.ctx);
                end if;
              else
                progress(bank)(command.constant_kind)<=progress(bank)(command.constant_kind)+words;status_o<=('0','1','0',ERR_NONE,command.ctx);
              end if;
              phase<=DONE;
            else index<=index+1;phase<=ACCEPT_WORD;end if;
          end if;
          when DONE => if done_ready_i='1' then phase<=IDLE;status_o<=C_STATUS_IDLE;end if;
        end case;
      end if;
    end if;
  end process;
end architecture;
