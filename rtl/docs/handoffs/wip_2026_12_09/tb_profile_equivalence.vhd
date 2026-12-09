-- Loader streaming profile check vs eat_image_pkg.valid_profile, over
-- single-word mutations of an exported profile.
library ieee;use ieee.std_logic_1164.all;use ieee.numeric_std.all;use ieee.std_logic_textio.all;use std.textio.all;use std.env.all;
use work.eat_config_pkg.all;use work.eat_types_pkg.all;use work.eat_math_pkg.all;use work.eat_image_pkg.all;
entity tb_profile_equivalence is generic(G_MODE:natural:=0;G_WORKLOAD:natural:=0;G_PATH:string:="./");end;
architecture test of tb_profile_equivalence is
 type words_t is array(natural range <>) of std_logic_vector(63 downto 0);
 impure function load return words_t is
  file f:text open read_mode is G_PATH&"memory.hex";variable l:line;variable a:words_t(0 to C_IMAGE_BANK_WORDS-1);
 begin for i in a'range loop readline(f,l);hread(l,a(i));end loop;return a;end;
 constant ROM:words_t:=load;
 function get_identity return identity_t is variable id:identity_t;
 begin for i in 0 to 7 loop id(32*i+31 downto 32*i):=ROM(region_offset(CONST_PROFILE)+32+i)(31 downto 0);end loop;return id;end;
 function get_profile return profile_t is variable p:profile_t;
 begin for i in p'range loop p(i):=signed(ROM(region_offset(CONST_PROFILE)+i));end loop;return p;end;
 constant ID:identity_t:=get_identity;constant BASE:profile_t:=get_profile;
 signal clk:std_logic:='0';signal rst:std_logic:='1';
 signal cv,cr,dv,dr,sv,sr,slast,av,ar:std_logic:='0';signal command:transfer_cmd_t:=C_TRANSFER_CMD_IDLE;signal status:status_t;
 signal data:std_logic_vector(63 downto 0):=(others=>'0');
 signal loaded_identity:identity_t;signal valid_banks:std_logic_vector(C_MODEL_BANKS-1 downto 0);
 signal wqv,wrv,wrr:std_logic:='0';signal wq:mem_req_t;signal wr:mem_rsp_t:=C_MEM_RSP_IDLE;
begin
 clk<=not clk after 5 ns;
 loader:entity work.eat_constant_loader(rtl) port map(clk_i=>clk,rst_i=>rst,cmd_valid_i=>cv,cmd_ready_o=>cr,cmd_i=>command,done_valid_o=>dv,done_ready_i=>dr,status_o=>status,
  s_valid_i=>sv,s_ready_o=>sr,s_data_i=>data,s_keep_i=>x"ff",s_last_i=>slast,identity_i=>ID,arm_valid_i=>av,arm_ready_o=>ar,
  arm_bank_i=>to_unsigned(0,4),arm_identity_i=>ID,identity_bank_i=>to_unsigned(0,4),loaded_identity_o=>loaded_identity,bank_valid_o=>valid_banks,
  mem_req_valid_o=>wqv,mem_req_ready_i=>'1',mem_req_o=>wq,mem_rsp_valid_i=>wrv,mem_rsp_ready_o=>wrr,mem_rsp_i=>wr);
 process(clk) begin
  if rising_edge(clk) then
   if wrv='1' and wrr='1' then wrv<='0';end if;
   if wqv='1' then wr<=((others=>'0'),wq.tag,'0');wrv<='1';end if;
  end if;
 end process;
 process
  procedure tick is begin wait until rising_edge(clk);wait for 1 ns;end;
  variable p:profile_t;variable want:boolean;variable got:std_logic;variable loads,rejects:natural:=0;
  procedure load_profile(q:profile_t;accept:boolean) is
  begin
   command<=(TRANSFER_CONSTANTS,to_unsigned(C_IMAGE_PROFILE_WORDS*8,32),to_unsigned(0,C_MEM_ADDR_BITS),CONST_PROFILE,
             (to_unsigned(0,32),mode_t'val(G_MODE),workload_t'val(G_WORKLOAD),to_unsigned(0,4)));cv<='1';
   loop wait until rising_edge(clk);exit when cr='1';end loop;wait for 1 ns;cv<='0';
   for i in 0 to C_IMAGE_PROFILE_WORDS-1 loop
    data<=std_logic_vector(q(i));slast<=flag(i+1=C_IMAGE_PROFILE_WORDS);sv<='1';
    loop wait until rising_edge(clk);exit when sr='1' or dv='1';end loop;wait for 1 ns;sv<='0';
    exit when dv='1';
   end loop;
   while dv/='1' loop tick;end loop;
   assert status.done='1' and status.error=flag(not accept) and (accept or status.code=ERR_PROTOCOL)
     report "MISMATCH word decision: expected accept="&boolean'image(accept)&" got error="&std_logic'image(status.error)&" code="&error_t'image(status.code) severity failure;
   dr<='1';tick;dr<='0';loads:=loads+1;if not accept then rejects:=rejects+1;end if;
  end;
  procedure try(q:profile_t) is
  begin
   load_profile(q,valid_profile(q,ID) and number(q,3)=G_WORKLOAD and number(q,4)=G_MODE);
  end;
  type values_t is array(natural range <>) of signed(63 downto 0);
  variable cand:values_t(0 to 10);
 begin
  tick;tick;rst<='0';tick;
  assert valid_profile(BASE,ID) report "Base profile invalid" severity failure;
  try(BASE);
  for i in 0 to C_IMAGE_PROFILE_WORDS-1 loop
   cand:=(BASE(i) xor to_signed(1,64), BASE(i)+1, BASE(i)-1, to_signed(0,64), to_signed(-1,64), to_signed(1,64),
          to_signed(4,64), to_signed(8,64), shift_left(to_signed(1,64),31), shift_left(to_signed(1,64),40), to_signed(51,64));
   for c in cand'range loop
    if cand(c)/=BASE(i) then p:=BASE;p(i):=cand(c);try(p);end if;
   end loop;
  end loop;
  report "PROFILE_EQUIVALENCE_PASS loads="&natural'image(loads)&" rejects="&natural'image(rejects);stop;wait;
 end process;
end;
