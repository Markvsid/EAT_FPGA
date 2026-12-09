-- ABI2 virtual regions mapped to compact resident-bank RAM. No logical holes stored.
library ieee;use ieee.std_logic_1164.all;use ieee.numeric_std.all;
use work.eat_config_pkg.all;use work.eat_types_pkg.all;use work.eat_math_pkg.all;use work.eat_image_pkg.all;
entity eat_model_memory is
 generic(G_BANKS:positive:=3;G_WORDS_PER_BANK:positive:=90112);
  port (
    clk_i : in std_logic;
    rst_i : in std_logic;
    req_valid_i : in std_logic;
    req_ready_o : out std_logic;
    req_i : in mem_req_t;
    rsp_valid_o : out std_logic;
    rsp_ready_i : in std_logic;
    rsp_o : out mem_rsp_t
  );
end entity;
architecture rtl of eat_model_memory is
 type lengths_t is array(0 to 8) of natural range 0 to C_IMAGE_BANK_WORDS;
 type banks_t is array(0 to G_BANKS-1) of lengths_t;
 signal counts:banks_t:=(others=>(others=>0));
 signal full:std_logic:='0';
 -- Keep the compact physical address space and leave four K26 URAMs free.
 -- Allocate complete 4K-word UltraRAM rows and put the remaining words in BRAM.
 function ultra_capacity(words : positive) return natural is
 begin
  if words/4096>60 then return 60*4096;end if;
  return (words/4096)*4096;
 end function;
 function allocated_depth(words : natural) return positive is
 begin
  if words=0 then return 1;end if;
  return words;
 end function;
 constant TOTAL_WORDS : positive := G_BANKS*G_WORDS_PER_BANK;
 constant ULTRA_WORDS : natural := ultra_capacity(TOTAL_WORDS);
 constant BLOCK_WORDS : natural := TOTAL_WORDS-ULTRA_WORDS;
 type ram_t is array(natural range <>) of std_logic_vector(63 downto 0);
 signal ultra_ram : ram_t(0 to allocated_depth(ULTRA_WORDS)-1);
 signal block_ram : ram_t(0 to allocated_depth(BLOCK_WORDS)-1);
 attribute ram_style : string;
 attribute ram_style of ultra_ram : signal is "ultra";
 attribute ram_style of block_ram : signal is "block";
 type read_selection_t is (NO_READ,ULTRA_READ,BLOCK_READ);
 signal read_selection : read_selection_t;
 signal ultra_data,block_data : std_logic_vector(63 downto 0);
 -- Two in-order stages. Accept: region decode, bounds, profile counts and
 -- physical address, registered. Access: URAM/BRAM read or byte write and the
 -- held response. Counts still update at acceptance, so the next request sees
 -- them; RAM accesses keep request order, so reads after writes see new data.
 signal advance,a_valid:std_logic:='0';
 signal a_error,a_ultra:boolean:=false;
 signal a_write:std_logic:='0';
 signal a_strobe:std_logic_vector(7 downto 0);
 signal a_data:std_logic_vector(63 downto 0);
 signal a_tag:unsigned(15 downto 0);
 signal a_address:natural range 0 to TOTAL_WORDS-1:=0;
 -- Region tables are registered from the counts. A count write blocks
 -- acceptance for the following cycle so the next request sees new tables.
 signal counts_settled:std_logic:='0';
 -- totals(bank) = profile words + all region counts, registered with the
 -- region tables, for the count-write capacity check.
 type totals_t is array(0 to G_BANKS-1) of natural range 0 to C_IMAGE_PROFILE_WORDS+9*C_IMAGE_BANK_WORDS;
 signal totals:totals_t;
 -- Per-region physical base and usable length (the count, clipped to the
 -- bank), registered from the counts so the accept decode is one add.
 type region_row_t is array(0 to 8) of natural range 0 to G_BANKS*G_WORDS_PER_BANK;
 type region_table_t is array(0 to G_BANKS-1) of region_row_t;
 signal region_bases,region_limits:region_table_t;
 -- Requests are registered on entry (r_*), decoded at acceptance (a_*) and
 -- performed in the RAM-access stage, all in order.
 signal r_valid,a_accept:std_logic:='0';
 signal r_req:mem_req_t:=C_MEM_REQ_IDLE;
 type bank_bases_t is array(0 to G_BANKS-1) of natural;
 function bank_bases return bank_bases_t is
  variable result:bank_bases_t;
 begin
  for bank in result'range loop result(bank):=bank*G_WORDS_PER_BANK;end loop;
  return result;
 end function;
 constant BANK_BASE:bank_bases_t:=bank_bases;
begin
 assert G_BANKS<=C_MODEL_BANKS and G_WORDS_PER_BANK>=C_IMAGE_PROFILE_WORDS report "Invalid model RAM capacity" severity failure;
 advance<=not full or rsp_ready_i;
 a_accept<=(not a_valid or advance) and counts_settled;
 req_ready_o<=(not r_valid or a_accept) and not rst_i;
 prefix_registers:process(clk_i)
  variable sum:natural;
 begin
  if rising_edge(clk_i) then
   for bank in 0 to G_BANKS-1 loop
    sum:=C_IMAGE_PROFILE_WORDS;
    for i in 0 to 8 loop
     region_bases(bank)(i)<=BANK_BASE(bank)+sum;
     if sum>=G_WORDS_PER_BANK then region_limits(bank)(i)<=0;
     elsif counts(bank)(i)<G_WORDS_PER_BANK-sum then region_limits(bank)(i)<=counts(bank)(i);
     else region_limits(bank)(i)<=G_WORDS_PER_BANK-sum;end if;
     sum:=sum+counts(bank)(i);
    end loop;
    totals(bank)<=sum;
   end loop;
  end if;
 end process;rsp_valid_o<=full and not rst_i;
 with read_selection select rsp_o.data<=
  ultra_data when ULTRA_READ,
  block_data when BLOCK_READ,
  (others=>'0') when others;
 process(clk_i)
  variable bank,offset,physical,relative,kind_index,total,new_length:natural;
  variable kind:constant_kind_t;
  variable found,bad,write_word:boolean;
 begin
  if rising_edge(clk_i) then
   if rst_i='1' then
    full<='0';a_valid<='0';r_valid<='0';counts_settled<='0';counts<=(others=>(others=>0));read_selection<=NO_READ;
    rsp_o.tag<=C_MEM_RSP_IDLE.tag;rsp_o.error<=C_MEM_RSP_IDLE.error;
   else
    counts_settled<='1';
    if advance='1' then
     -- The access stage takes the pending request; a new one may replace it below.
     full<=a_valid;a_valid<='0';
     if a_valid='1' then
      read_selection<=NO_READ;rsp_o.tag<=a_tag;rsp_o.error<=flag(a_error);
      if a_error then null;
      elsif a_ultra then
       if a_write='1' then
        for byte in 0 to 7 loop
         if a_strobe(byte)='1' then
          ultra_ram(a_address)(byte*8+7 downto byte*8)<=a_data(byte*8+7 downto byte*8);
         end if;
        end loop;
       else ultra_data<=ultra_ram(a_address);read_selection<=ULTRA_READ;end if;
      else
       if a_write='1' then
        for byte in 0 to 7 loop
         if a_strobe(byte)='1' then
          block_ram(a_address)(byte*8+7 downto byte*8)<=a_data(byte*8+7 downto byte*8);
         end if;
        end loop;
       else block_data<=block_ram(a_address);read_selection<=BLOCK_READ;end if;
      end if;
     end if;
    end if;
    if a_accept='1' then
    a_valid<=r_valid;
    if r_valid='1' then
     a_tag<=r_req.tag;a_write<=r_req.write_enable;a_strobe<=r_req.write_strobe;a_data<=r_req.write_data;
     bank:=to_integer(r_req.address)/C_IMAGE_BANK_WORDS;offset:=to_integer(r_req.address) mod C_IMAGE_BANK_WORDS;
     physical:=0;found:=false;bad:=bank>=G_BANKS;kind:=CONST_PROFILE;relative:=0;kind_index:=0;
     if not bad then
      for candidate in constant_kind_t loop
       if offset>=region_offset(candidate) and offset<region_offset(candidate)+region_words(candidate) then kind:=candidate;relative:=offset-region_offset(candidate);found:=true;end if;
      end loop;
      if not found then bad:=true;
      elsif kind=CONST_PROFILE then
       if relative>=C_IMAGE_PROFILE_WORDS then bad:=true;else physical:=BANK_BASE(bank)+relative;end if;
      else
       kind_index:=constant_kind_t'pos(kind);
       if relative>=region_limits(bank)(kind_index) then bad:=true;
       else physical:=region_bases(bank)(kind_index)+relative;end if;
      end if;
     end if;
     write_word:=r_req.write_enable='1' and r_req.write_strobe/=x"00";
     if not bad and write_word then
      if kind=CONST_PROFILE then
       if r_req.write_strobe/=x"ff" then bad:=true;
       elsif relative>=16 and relative<=24 then
        kind_index:=relative-16;
        if unsigned(r_req.write_data)>region_words(constant_kind_t'val(kind_index)) then bad:=true;
        else
         new_length:=to_integer(unsigned(r_req.write_data));total:=totals(bank)-counts(bank)(kind_index)+new_length;
         if total>G_WORDS_PER_BANK then bad:=true;else counts(bank)(kind_index)<=new_length;counts_settled<='0';end if;
        end if;
       elsif relative=0 then counts(bank)<=(others=>0);counts_settled<='0';end if;
      elsif r_req.write_strobe/=x"ff" and kind/=CONST_WEIGHT then bad:=true;
      elsif not valid_constant(kind,signed(r_req.write_data)) then bad:=true;end if;
     end if;
     a_error<=bad;
     if physical<ULTRA_WORDS then a_ultra<=true;a_address<=physical;
     else a_ultra<=false;a_address<=physical-ULTRA_WORDS;end if;
    end if;
    end if;
    -- Input register: the accept decode starts from a local register.
    if req_ready_o='1' then r_valid<=req_valid_i;r_req<=req_i;end if;
   end if;
  end if;
 end process;
end;
