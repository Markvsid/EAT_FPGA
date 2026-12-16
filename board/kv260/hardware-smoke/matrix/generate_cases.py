from pathlib import Path
import hashlib
import json
import sys

import argparse
import shutil
import tempfile
import numpy as np

root = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(root / 'rtl/scripts'))
from export_image import build, write_words

parser = argparse.ArgumentParser(description='Generate the six KV260 smoke-test fixtures')
parser.add_argument('output', type=Path)
workspace = parser.parse_args().output.resolve()
workspace.mkdir(parents=True, exist_ok=True)
shutil.copyfile(root / 'rtl/config/image_schema.json', workspace / 'image_schema.json')
cases = {}
for workload in ("har", "speech"):
    for bank, mode in enumerate(("quality", "balanced", "energy_saver")):
        name = f"{workload}_{mode}_seed17"
        export = root / "results/alignment_study/exports" / name
        golden = root / "results/alignment_study/test" / name / "golden_vectors.npz"
        manifest = (export / "manifest.json").read_bytes()
        # The exporter includes the exact manifest bytes in the image identity.
        # Reproduce the CRLF checkout used to construct the board-tested images.
        manifest = manifest.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        with tempfile.TemporaryDirectory() as temporary:
            staged_export = Path(temporary)
            (staged_export / "manifest.json").write_bytes(manifest)
            shutil.copyfile(export / "constants.npz", staged_export / "constants.npz")
            _, _, memory, identity = build(staged_export)
        target = workspace / name
        target.mkdir(exist_ok=True)
        write_words(target / "memory.hex", memory)
        with np.load(golden) as vectors:
            samples = vectors["input_int8"].astype(np.int8).tobytes()
            logits = [int(value) for value in vectors["logits"].flat]
        assert len(samples) == (1152 if workload == "har" else 2560)
        assert len(logits) == (6 if workload == "har" else 35)
        write_words(target / "input.hex", [
            int.from_bytes(samples[i:i + 8], "little") for i in range(0, len(samples), 8)
        ])
        write_words(target / "logits.hex", logits)
        cases[name] = {
            "bank": bank, "identity": identity,
            "export_manifest_sha256": hashlib.sha256(manifest).hexdigest(),
            "golden_vectors_sha256": hashlib.sha256(golden.read_bytes()).hexdigest(),
            "input_sha256": hashlib.sha256(samples).hexdigest(),
        }
        print(name, len(samples), len(logits), identity, flush=True)
(workspace / "cases.json").write_text(json.dumps(cases, indent=2) + "\n")
