"""Hash the local research package without datasets, environments or binaries."""
import hashlib
import json
import subprocess
from pathlib import Path


def main():
    paths = []
    for folder in ["model", "golden", "native", "architecture", "host", "config", "tests", "paper", "results", "exports", "rtl", "Paper_Template", ".github"]:
        paths.extend(p for p in Path(folder).rglob("*") if p.is_file())
    paths.extend(Path(p) for p in ["README.md", "requirements.txt", "requirements.lock", ".gitignore", ".gitattributes",
                                "Report_Template/FPGA_Energy_Efficient_Transformer_Research_Plan_2-Month_Extended.docx"])
    paths.extend(Path(".").glob("*.py"))  # Include the guarded Vivado launchers and their tests.
    files = {}
    for path in sorted(paths):
        if path.parts[:2] == ('rtl', 'build'):
            continue
        if path.parts[:3] == ('paper', 'latex', 'build'):
            continue
        if path.parent == Path('paper/latex') and (path.suffix in ['.aux', '.bbl', '.blg', '.log', '.out', '.fls', '.xdv', '.toc', '.bcf'] or path.name in ['main.pdf', 'main.synctex.gz', 'main.fdb_latexmk', 'main.run.xml']):
            continue
        if "__pycache__" in path.parts or path.suffix in [".pyc", ".dylib", ".so"] or path.name in ["artifact_manifest.json", ".DS_Store"]:
            continue
        if path.name.startswith('~$') or (path.name.startswith('.~lock.') and path.name.endswith('#')):
            continue
        with path.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        files[str(path)] = {"bytes": path.stat().st_size, "sha256": digest}
    manifest = {"status": "software_and_functional_rtl_package_target_hardware_gates_incomplete",
                "parent_git_commit_at_capture": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                "completed_training_runs": len(list(Path("results/runs").glob("*/metrics.json"))),
                "completed_independent_integer_comparisons": len(list(Path("results/integer/calibrated").glob("*/metrics.json"))),
                "completed_shared_family_integer_comparisons": len(list(Path("results/integer/joint").glob("*/metrics.json"))),
                "completed_heldout_checkpoint_mode_evaluations": len(list(Path("results/python_study/test").glob("*/metrics.json"))),
                "completed_robustness_evaluations": len(list(Path("results/python_study/robustness").glob("*seed*.json"))),
                "completed_aligned_training_runs": len(list(Path("results/alignment_study/runs").glob("*/metrics.json"))),
                "completed_aligned_validation_comparisons": len(list(Path("results/alignment_study/validation").glob("*/metrics.json"))),
                "completed_aligned_subsequent_test_comparisons": len(list(Path("results/alignment_study/test").glob("*/metrics.json"))),
                "completed_shared_release_validation_comparisons": len(list(Path("results/software_release_v1/validation").glob("*/metrics.json"))),
                "completed_shared_release_test_comparisons": len(list(Path("results/software_release_v1/test").glob("*/metrics.json"))),
                "completed_final_release_robustness_settings": len(list(Path("results/software_release_v1/robustness").glob("*/metrics.json"))),
                "files": files, "excluded": ["downloaded/prepared datasets", "virtual environment", "native compiled libraries", "local tool archives", "RTL build products", "LaTeX build products and generated Overleaf packages", "temporary Office lock files", "Git internals"]}
    Path("results/artifact_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"files": len(files), "bytes": sum(p["bytes"] for p in files.values()),
                      "completed_training_runs": manifest["completed_training_runs"]}))


if __name__ == "__main__":
    main()
