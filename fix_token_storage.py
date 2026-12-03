r"""Apply the token-compactor storage candidate from the EAT_FPGA root.
Run: py -3.12 -E .\fix_token_storage.py
Only recognized original token-compactor RTL is replaced, with a byte-exact backup.
Requires the previously verified attention storage patch. No arithmetic or cycle changes.
Vivado mapping/timing of this candidate is pending; this does not program the board.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

SOURCE = 'rtl/tokens/eat_token_compactor.vhd'
ORIGINAL_SHA256 = 'c0f3c25fc0bfe6185e57ef22c4e7976a240270276bfb36823d47a5b0ec786960'
CANDIDATE_SHA256 = '3a6af8bb2b09bfe7143a0461a072f7225575b87ea29532fc0b84e42b5eb767ad'
REQUIRED_ATTENTION_SHA256 = 'b45523246180fc8104c1f10770e4fcb20db4926b13f6a848053bd8b4266248c7'
VALIDATION = {'status': 'functional_candidate_passed', 'original_baseline_commit': '4f3e1519c12943f113e1cd76e36207861f02c040', 'attention_candidate_commit': '06e0509', 'gate_cases': 8, 'gate_exact_values': 24832, 'gate_cycles_match_archived': True, 'core_cases': [{'case': 'har_energy_saver_seed17', 'model': 'har_energy_saver_seed17', 'input_pattern': 'golden', 'input_sha256': '78d292eaea1a51889c653b159ff77eb68b24c6da65b282bb94176b94d9774e59', 'status': 'passed', 'identity': 'c014e35defeba0111225baea264aceb7e9a1e3f4b053bd9a0c68f42ea75fc604', 'exact_logits': 6, 'cycles_simulated': 4888803, 'diagnostic_counters': {'bubble': 3839234, 'memory_wait': 6462, 'nonlinear_wait': 874481}, 'active_mac_products': 7332608, 'boundary_saturations': 0, 'vectors_sha256': 'e5a035d9e0eba63eebf78a525c15924ac7090d5b3d0735589d55cb8f09e57037'}, {'case': 'speech_energy_saver_seed17_checkerboard', 'model': 'speech_energy_saver_seed17', 'input_pattern': 'checkerboard', 'input_sha256': '6cf2de8a44ae9352071ce014f4d3f2e21273e9be39c8ac6f883ec2a7db35c885', 'status': 'passed', 'identity': '10dfa3f1e600cda5d5b56f41dac1fb66ffc0741a3e992f87bb3aa1dec2d8d180', 'exact_logits': 35, 'cycles_simulated': 4991510, 'diagnostic_counters': {'bubble': 3937967, 'memory_wait': 6780, 'nonlinear_wait': 874495}, 'active_mac_products': 7516544, 'boundary_saturations': 320, 'vectors_sha256': None}], 'core_cycles_and_counters_match_archived': True, 'ghdl_token_ram_inference': {'banks': 32, 'width': 24, 'depth': 128, 'total_bits': 98304}, 'installer_checks': ['LF and CRLF source acceptance', 'exact original byte backup', 'idempotence', 'unknown token source rejection', 'unverified attention source rejection', 'inventory failure rollback', 'real original checkout with verified attention patch inventory before and after installation'], 'physical_validation': 'pending: Vivado mapping/timing of the compactor candidate, wrapper synthesis, routed timing and board operation have not been established', 'attention_timing': 'Previous attention Vivado synthesis completed but 5 ns WNS was -9.741 ns; no timing repair is included in this token-storage change'}
CANDIDATE = '-- Functional VHDL-2008; synchronous reset and accepted-transfer state updates.\n-- Chronological retained groups/summary emission with original-index tracking and actual count.\nlibrary ieee;\nuse ieee.std_logic_1164.all;\nuse ieee.numeric_std.all;\nuse work.eat_config_pkg.all;\nuse work.eat_types_pkg.all;\nuse work.eat_math_pkg.all;\n\nentity eat_token_compactor is\n  generic (\n    G_ALLOW_STUB_SIM : boolean := false;\n    G_SCORE_BASE : natural := 32768\n  );\n  port (\n    clk_i : in std_logic;\n    rst_i : in std_logic;\n    cmd_valid_i : in std_logic;\n    cmd_ready_o : out std_logic;\n    cmd_i : in gate_cmd_t;\n    done_valid_o : out std_logic;\n    done_ready_i : in std_logic;\n    status_o : out status_t;\n    decision_valid_i : in std_logic;\n    decision_ready_o : out std_logic;\n    decision_i : in group_decision_t;\n    s_valid_i : in std_logic;\n    s_ready_o : out std_logic;\n    s_data_i : in state_beat_t;\n    m_valid_o : out std_logic;\n    m_ready_i : in std_logic;\n    m_data_o : out state_beat_t;\n    mem_req_valid_o : out std_logic;\n    mem_req_ready_i : in std_logic;\n    mem_req_o : out mem_req_t;\n    mem_rsp_valid_i : in std_logic;\n    mem_rsp_ready_o : out std_logic;\n    mem_rsp_i : in mem_rsp_t\n  );\nend entity;\n\narchitecture rtl of eat_token_compactor is\n  type phase_t is (IDLE,DECISION,COLLECT,SCORE_REQ,SCORE_RSP,SELECT_GROUP,SUMMARIZE,SUM_DIV_START,SUM_DIV_WAIT,EMIT,DONE);\n  signal phase : phase_t := IDLE;\n  -- One write/read port per token-within-group and feature lane. This supports\n  -- both eight-lane retained emission and four-token summary reads unchanged.\n  constant FEATURE_WORDS : positive := C_WIDTH/C_LANES;\n  type token_memory_t is array(0 to (C_MAX_TOKENS/C_GROUP_SIZE)*FEATURE_WORDS-1)\n    of std_logic_vector(C_STATE_BITS-1 downto 0);\n  type token_reads_t is array(0 to C_GROUP_SIZE-1) of state_vec_t(0 to C_LANES-1);\n  type scores_t is array(0 to C_MAX_TOKENS-1) of state_t;\n  signal token_reads : token_reads_t;\n  signal collect_accept : std_logic;\n  attribute ram_style : string;\n  signal scores : scores_t;\n  signal summary : state_vec_t(0 to C_WIDTH-1);\n  signal command : gate_cmd_t := C_GATE_CMD_IDLE;\n  signal decision_reg : group_decision_t := C_GROUP_DECISION_IDLE;\n  signal input_token,score_token,output_token : natural range 0 to C_MAX_TOKENS-1 := 0;\n  signal feature : natural range 0 to C_WIDTH-1 := 0;\n  signal group_index : natural range 0 to C_MAX_TOKENS/C_GROUP_SIZE-1 := 0;\n  signal retained_token : natural range 0 to C_GROUP_SIZE-1 := 0;\n  signal summary_mode : std_logic := \'0\';\n\n  signal divide_numerator:wide_t;\n  signal divide_denominator:unsigned(63 downto 0);\n  signal divide_ready,divide_valid,divide_zero,divide_overflow:std_logic;\n  signal divide_result:wide_t;\nbegin\n  assert C_WIDTH mod C_LANES=0 and C_MAX_TOKENS mod C_GROUP_SIZE=0\n    report "Token storage requires complete feature words and token groups" severity failure;\n  collect_accept<=flag(rst_i=\'0\' and phase=COLLECT and s_valid_i=\'1\' and\n    s_data_i.ctx=command.ctx and s_data_i.token=input_token and s_data_i.feature_base=feature and\n    s_data_i.keep=x"ff" and s_data_i.last=flag(input_token+1=command.tokens and feature+C_LANES=C_WIDTH));\n  token_banks:for token_bank in 0 to C_GROUP_SIZE-1 generate\n    feature_banks:for lane in 0 to C_LANES-1 generate\n      signal memory : token_memory_t;\n      attribute ram_style of memory : signal is "distributed";\n    begin\n      process(clk_i)\n      begin\n        if rising_edge(clk_i) then\n          if collect_accept=\'1\' and input_token mod C_GROUP_SIZE=token_bank then\n            memory((input_token/C_GROUP_SIZE)*FEATURE_WORDS+feature/C_LANES)<=std_logic_vector(s_data_i.data(lane));\n          end if;\n        end if;\n      end process;\n      token_reads(token_bank)(lane)<=signed(memory(group_index*FEATURE_WORDS+feature/C_LANES));\n    end generate;\n  end generate;\n  assert phase/=COLLECT or feature mod C_LANES=0\n    report "Token collection requires a lane-aligned feature base" severity failure;\n  assert phase/=EMIT or feature mod C_LANES=0\n    report "Token emission requires a lane-aligned feature base" severity failure;\n  divider:entity work.eat_round_divide(rtl) port map(clk_i=>clk_i,rst_i=>rst_i,s_valid_i=>flag(phase=SUM_DIV_START),s_ready_o=>divide_ready,\n    numerator_i=>divide_numerator,denominator_i=>divide_denominator,m_valid_o=>divide_valid,m_ready_i=>flag(phase=SUM_DIV_WAIT),\n    quotient_o=>divide_result,divide_by_zero_o=>divide_zero,overflow_o=>divide_overflow);\n  cmd_ready_o<=flag(phase=IDLE) and not rst_i;done_valid_o<=flag(phase=DONE) and not rst_i;\n  decision_ready_o<=flag(phase=DECISION) and not rst_i;s_ready_o<=flag(phase=COLLECT) and not rst_i;\n  m_valid_o<=flag(phase=EMIT) and not rst_i;\n  mem_req_valid_o<=flag(phase=SCORE_REQ) and not rst_i;mem_rsp_ready_o<=flag(phase=SCORE_RSP) and not rst_i;\n  mem_req_o<=(to_unsigned(G_SCORE_BASE+score_token,C_MEM_ADDR_BITS),(others=>\'0\'),x"00",\'0\',(others=>\'0\'));\n  process(all)\n    variable beat : state_beat_t;\n  begin\n    beat:=C_STATE_BEAT_IDLE;beat.token:=output_token;beat.feature_base:=feature;beat.ctx:=command.ctx;beat.keep:=(others=>\'1\');\n    beat.last:=flag(output_token+1=decision_reg.output_tokens and feature+C_LANES=C_WIDTH);\n    for i in 0 to C_LANES-1 loop\n      if feature+i<C_WIDTH then\n        if summary_mode=\'1\' then beat.data(i):=summary(feature+i);\n        else beat.data(i):=token_reads(retained_token)(i);end if;\n      end if;\n    end loop;\n    m_data_o<=beat;\n  end process;\n  process(clk_i)\n    variable count,expected_count : natural;\n    variable bad : boolean;\n    variable numerator,denominator,importance : signed(63 downto 0);\n    variable product : signed(127 downto 0);\n    variable value : signed(63 downto 0);\n  begin\n    if rising_edge(clk_i) then\n      if rst_i=\'1\' then phase<=IDLE;status_o<=C_STATUS_IDLE;\n      else\n        case phase is\n          when IDLE => if cmd_valid_i=\'1\' then\n            command<=cmd_i;input_token<=0;feature<=0;score_token<=0;output_token<=0;group_index<=0;retained_token<=0;\n            if cmd_i.tokens=0 or cmd_i.tokens mod C_GROUP_SIZE/=0 or cmd_i.keep_groups>cmd_i.tokens/C_GROUP_SIZE or\n               G_SCORE_BASE+cmd_i.tokens>2**C_MEM_ADDR_BITS then status_o<=(\'0\',\'1\',\'1\',ERR_DIMENSION,cmd_i.ctx);phase<=DONE;\n            else status_o<=(\'1\',\'0\',\'0\',ERR_NONE,cmd_i.ctx);phase<=DECISION;end if;\n          end if;\n          when DECISION => if decision_valid_i=\'1\' then\n            count:=0;bad:=decision_i.ctx/=command.ctx;\n            for i in decision_i.retained\'range loop\n              if decision_i.retained(i)=\'1\' then\n                if i>=command.tokens/C_GROUP_SIZE then bad:=true;else count:=count+1;end if;\n              end if;\n            end loop;\n            expected_count:=count*C_GROUP_SIZE;if command.use_rts=\'1\' then expected_count:=expected_count+command.tokens/C_GROUP_SIZE-count;end if;\n            if bad or count/=command.keep_groups or expected_count/=decision_i.output_tokens or expected_count=0 then\n              status_o<=(\'0\',\'1\',\'1\',ERR_PROTOCOL,command.ctx);phase<=DONE;\n            else decision_reg<=decision_i;phase<=COLLECT;end if;\n          end if;\n          when COLLECT => if s_valid_i=\'1\' then\n            if s_data_i.ctx/=command.ctx or s_data_i.token/=input_token or s_data_i.feature_base/=feature or s_data_i.keep/=x"ff" or\n               s_data_i.last/=flag(input_token+1=command.tokens and feature+C_LANES=C_WIDTH) then\n              status_o<=(\'0\',\'1\',\'1\',ERR_PROTOCOL,command.ctx);phase<=DONE;\n            else\n              -- All feature banks accept this same validated transfer edge.\n              if feature+C_LANES=C_WIDTH then\n                feature<=0;\n                if input_token+1=command.tokens then\n                  if command.use_rts=\'1\' and command.keep_groups<command.tokens/C_GROUP_SIZE then phase<=SCORE_REQ;\n                  else phase<=SELECT_GROUP;end if;\n                else input_token<=input_token+1;end if;\n              else feature<=feature+C_LANES;end if;\n            end if;\n          end if;\n          when SCORE_REQ => if mem_req_ready_i=\'1\' then phase<=SCORE_RSP;end if;\n          when SCORE_RSP => if mem_rsp_valid_i=\'1\' then\n            if mem_rsp_i.error=\'1\' or mem_rsp_i.tag/=0 or not fits(signed(mem_rsp_i.data),C_STATE_BITS) then\n              status_o<=(\'0\',\'1\',\'1\',ERR_PROTOCOL,command.ctx);phase<=DONE;\n            else\n              scores(score_token)<=resize(signed(mem_rsp_i.data),C_STATE_BITS);\n              if score_token+1=command.tokens then phase<=SELECT_GROUP;else score_token<=score_token+1;phase<=SCORE_REQ;end if;\n            end if;\n          end if;\n          when SELECT_GROUP =>\n            feature<=0;retained_token<=0;\n            if decision_reg.retained(group_index)=\'1\' then summary_mode<=\'0\';phase<=EMIT;\n            elsif command.use_rts=\'1\' then summary_mode<=\'1\';phase<=SUMMARIZE;\n            elsif group_index+1=command.tokens/C_GROUP_SIZE then status_o<=(\'0\',\'1\',\'0\',ERR_NONE,command.ctx);phase<=DONE;\n            else group_index<=group_index+1;end if;\n          when SUMMARIZE =>\n            numerator:=(others=>\'0\');denominator:=(others=>\'0\');\n            for i in 0 to C_GROUP_SIZE-1 loop\n              importance:=resize(scores(group_index*C_GROUP_SIZE+i),64);if importance<0 then importance:=-importance;end if;\n              importance:=importance+2**C_STATE_FRAC;denominator:=denominator+importance;\n              product:=resize(token_reads(i)(feature mod C_LANES),64)*importance;numerator:=numerator+resize(product,64);\n            end loop;\n            if not fits(numerator,C_SUMMARY_NUM_BITS) or denominator<=0 then status_o<=(\'0\',\'1\',\'1\',ERR_OVERFLOW,command.ctx);phase<=DONE;\n            else divide_numerator<=numerator;divide_denominator<=unsigned(denominator);phase<=SUM_DIV_START;end if;\n          when SUM_DIV_START => if divide_ready=\'1\' then phase<=SUM_DIV_WAIT;end if;\n          when SUM_DIV_WAIT => if divide_valid=\'1\' then\n            if divide_zero=\'1\' or divide_overflow=\'1\' or not fits(divide_result,C_STATE_BITS) then status_o<=(\'0\',\'1\',\'1\',ERR_OVERFLOW,command.ctx);phase<=DONE;\n            else\n              summary(feature)<=resize(divide_result,C_STATE_BITS);\n              if feature+1=C_WIDTH then feature<=0;phase<=EMIT;else feature<=feature+1;phase<=SUMMARIZE;end if;\n            end if;\n          end if;\n          when EMIT => if m_ready_i=\'1\' then\n            if feature+C_LANES<C_WIDTH then feature<=feature+C_LANES;\n            elsif output_token+1=decision_reg.output_tokens then status_o<=(\'0\',\'1\',\'0\',ERR_NONE,command.ctx);phase<=DONE;\n            else\n              output_token<=output_token+1;feature<=0;\n              if summary_mode=\'0\' and retained_token+1<C_GROUP_SIZE then retained_token<=retained_token+1;\n              else group_index<=group_index+1;phase<=SELECT_GROUP;end if;\n            end if;\n          end if;\n          when DONE => if done_ready_i=\'1\' then phase<=IDLE;status_o<=C_STATUS_IDLE;end if;\n        end case;\n      end if;\n    end if;\n  end process;\nend architecture;\n'

def normalized_hash(data):
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def write_atomic(path, data):
    temporary = path.with_name(path.name + ".token-tmp")
    with temporary.open("xb") as stream:
        stream.write(data)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def check_inventory(root):
    result = subprocess.run(
        [sys.executable, "-E", str(root / "rtl/scripts/check_scaffold.py"),
         "--require-implemented", "eat_platform_wrapper"],
        cwd=root, capture_output=True, text=True, timeout=60)
    if result.stdout:
        print(result.stdout, end="", flush=True)
    if result.returncode:
        raise RuntimeError("Implementation inventory check failed:\n" + result.stderr)


def apply(root, check_only=False):
    target = root / SOURCE
    if not (root / "rtl/scripts/check_scaffold.py").is_file() or not target.is_file():
        raise RuntimeError("Open PowerShell in C:\\Users\\Mason\\EAT_FPGA and run this script there.")
    original = target.read_bytes()
    current = normalized_hash(original)
    if current not in (ORIGINAL_SHA256, CANDIDATE_SHA256):
        raise RuntimeError("Token-compactor RTL differs from both recognized versions. Nothing was changed.")
    attention = root / "rtl/attention/eat_streaming_attention_engine.vhd"
    if normalized_hash(attention.read_bytes()) != REQUIRED_ATTENTION_SHA256:
        raise RuntimeError("The verified attention-storage patch must be installed first. Nothing was changed.")
    check_inventory(root)
    if current == CANDIDATE_SHA256:
        print("TOKEN_STORAGE_CANDIDATE_ALREADY_APPLIED")
        return
    if check_only:
        print("TOKEN_STORAGE_ORIGINAL_RECOGNIZED: ready to apply")
        return
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup = root / "rtl/build/token_storage_candidate" / timestamp
    backup.mkdir(parents=True, exist_ok=False)
    saved = backup / target.name
    saved.write_bytes(original)
    evidence = dict(VALIDATION)
    evidence.update({"source": SOURCE, "original_normalized_sha256": ORIGINAL_SHA256,
                     "candidate_normalized_sha256": CANDIDATE_SHA256,
                     "backup": str(saved), "status": "backed_up"})
    metadata = backup / "candidate_validation.json"
    metadata.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    replacement = CANDIDATE.encode("utf-8")
    if normalized_hash(replacement) != CANDIDATE_SHA256:
        raise RuntimeError("Embedded candidate checksum failed. Nothing was changed.")
    try:
        write_atomic(target, replacement)
        check_inventory(root)
    except Exception:
        write_atomic(target, original)
        evidence["status"] = "rolled_back"
        metadata.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        raise
    evidence["status"] = "candidate_applied_physical_validation_pending"
    metadata.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print("Backup:", saved)
    print("TOKEN_STORAGE_CANDIDATE_APPLIED")
    print("Next: rerun the 15-minute token-compactor probe. Vivado mapping/timing is not yet verified.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check source and inventory without edits")
    args = parser.parse_args()
    try:
        apply(Path.cwd(), args.check)
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        print("STOP:", error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
