from pathlib import Path
import argparse
import hashlib, json, sys, zipfile
import numpy as np
root = Path(__file__).resolve().parents[4]
parser = argparse.ArgumentParser(description="Prepare the official HAR partition for hardware verification")
parser.add_argument("--data-dir", type=Path, default=root / "data/har")
parser.add_argument("--output", type=Path, default=Path("kv260-har-holdout.zip"))
args = parser.parse_args()
d = args.data_dir
with np.load(d/"test.npz") as f:
    x,y=f["x"],f["y"]
assert x.shape==(2947,128,9)
cases={}
files={}
for mode in ("quality","balanced","energy_saver"):
    name=f"har_{mode}_seed17"
    directory=root/"results/alignment_study/test"/name
    manifest=json.loads((root/"results/alignment_study/exports"/name/"manifest.json").read_text())
    shift=manifest["input_q12_shift"]
    with np.load(directory/"predictions.npz") as p:
        logits=p["integer_logits_q12"].astype("<i4")
        assert np.array_equal(p["labels"],y)
    q=np.clip(np.rint(x/2.**(shift-12)),-128,127).astype(np.int8)
    with np.load(directory/"golden_vectors.npz") as g:
        matches=np.all(q.reshape(2947,-1)==g["input_int8"].reshape(1,-1),axis=1)
        assert matches[0] and np.array_equal(logits[0],g["logits"]),name
    assert logits.shape==(2947,6)
    frame_path=f"frames_shift{shift}.bin"
    logit_path=f"{name}_logits.bin"
    files[frame_path]=q.tobytes()
    files[logit_path]=logits.tobytes()
    cases[name]={"input":frame_path,"expected":logit_path,"input_shift":shift,
                 "input_sha256":hashlib.sha256(files[frame_path]).hexdigest(),
                 "expected_sha256":hashlib.sha256(files[logit_path]).hexdigest(),
                 "ground_truth_reference_accuracy":float(np.mean(logits.argmax(axis=1)==y))}
with zipfile.ZipFile(args.output,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as bundle:
    for name,data in files.items():
        bundle.writestr(name,data)
    bundle.writestr("labels.bin",y.astype("<i4").tobytes())
    bundle.writestr("holdout.json",json.dumps({"cases":cases,"frames":len(y),"frame_bytes":1152,
        "dataset_archive_sha256":json.loads((d/"manifest.json").read_text())["archive_sha256"]},indent=2))
print(json.dumps(cases,indent=2))
