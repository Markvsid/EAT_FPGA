# Paper editing handoff for research partners

Prepared 11 December 2026. Manuscript baseline: `4dfd39e` on `main`.

**Edit [EAT_FPGA_Lite.tex](EAT_FPGA_Lite.tex) at repository root.** All paper
text, equations, tables, figures and BibTeX records are in that one file. Work on
your own Git branch, open a pull request, and have a partner review the changes
before merging into `main`. The group will later copy the accepted version into
Overleaf.

Repository: <https://github.com/Markvsid/EAT_FPGA>

## Current paper and governing instructions

The manuscript is an 18-page ACM Small/TRETS internal results draft with twelve
tables, three editable figures and twelve references. It documents training,
HAR/Speech Commands software results, integer alignment, selected VHDL simulations
and integrated K26 synthesis. Board measurements remain unfinished.

The controlling scientific instructions are the
[Word research plan](Report_Template/FPGA_Energy_Efficient_Transformer_Research_Plan_2-Month_Extended.docx),
especially Paper 1 scope in Section 14 and the evidence checklist in Section 17.
The supplied ACM sample controls formatting. See [PAPER_README.md](PAPER_README.md)
for the results and remaining work, and the
[submission checklist](paper/latex/SUBMISSION_CHECKLIST.md) before finalizing claims.

You do **not** need Vivado, an FPGA, raw datasets or the model-training dependencies
to edit the paper. Source checking needs Python 3.12 or newer; local compilation
also needs a LaTeX compiler. GitHub CI can supply the PDF instead.

## 1. Get access and clone the repository

The repository owner must grant your GitHub account write access before you can
push branches here. Accept the invitation and authenticate Git using your own
account. This handoff does not grant permissions; do not share credentials.
Without write access, fork the repository, push changes to your fork, and open a
pull request into `Markvsid/EAT_FPGA:main`.

For a first checkout, run these commands in your projects folder:

```sh
git clone -c core.autocrlf=false https://github.com/Markvsid/EAT_FPGA.git
cd EAT_FPGA
```

The clone option preserves source/evidence bytes instead of converting LF to
CRLF on Windows; it is local to this new checkout. If an existing Windows
checkout fails a byte-hash check because of line endings, use a fresh checkout
with the command above and bring your writing changes across deliberately. Do
not rewrite frozen hashes or discard your work to silence the failure.

If you already have a checkout, open a terminal in its root instead. Check your
Git identity with `git config user.name` and `git config user.email`. If needed,
set it for this checkout, replacing these examples with your own details:

```sh
git config user.name "Your Full Name"
git config user.email "YOUR_GITHUB_EMAIL"
```

Use your GitHub-associated or GitHub-provided private email.

## 2. Start a writing branch

Run `git status --short` first. If files are listed, save/commit your existing
work on its current branch before switching; do not discard it. From a clean
working tree:

```sh
git switch main
git pull --ff-only origin main
git switch -c paper/yourname-topic
```

Replace `yourname-topic` with a unique name, such as `alex-training-methods`, and
use that same branch name in later commands. Do not reuse a partner's branch or
the historical `paper/trets-results` branch for new work.

Agree on section ownership before editing. Edits to different sections of the
same file usually merge cleanly; coordinate simultaneous rewrites of the same
paragraphs. Avoid reformatting the entire file or changing its line endings.

## 3. Find the right place to edit

Open root `EAT_FPGA_Lite.tex` in your preferred text editor. Search by labels
rather than line numbers, which change as the paper grows.

| Area | Search in the root source |
| --- | --- |
| Title, authors and format | `\title`, `\author`, `\affiliation`, `\documentclass` |
| Abstract | `\begin{abstract}` |
| Introduction / related work | `sec:introduction`, `sec:related-work` |
| Datasets, splits and workload shapes | `sec:workloads` |
| Modes, training and numerical contract | `sec:codesign` |
| Architecture and interfaces | `sec:microarchitecture` |
| Analytical model and its discrepancies | `sec:model` |
| Synthesis, board build flow and provenance | `sec:implementation` |
| Accuracy, simulations and measurement protocol | `sec:evaluation` |
| Limitations / conclusion | `sec:limitations`, `sec:conclusion` |
| Bibliography records | `\begin{filecontents*}` |
| Explicit unfinished writing | `\writingtask` |

Use `\cite{key}` with the embedded bibliography and `\label`/`\ref` for
cross-references. Figures are editable TikZ/PGFPlots code. There is no separate
bibliography or figure upload to maintain.

Keep the `% BEGIN EVIDENCE TABLE/FIGURE` and `% END EVIDENCE ...` markers intact.
Their contents are generated from frozen evidence, so do not change their numbers
by hand. Reference tables are in `paper/latex/tables/`; snapshots and hashes are
in `paper/latex/data/`. For an intentional evidence update, preserve its source
report/revision/provenance, update the relevant generator, then run:

```sh
python3 paper/latex/scripts/refresh_evidence.py
python3 paper/latex/scripts/check_project.py
```

Refresh is unnecessary for ordinary prose edits. It does not train models or
conduct experiments. Do not edit `paper/latex/main.tex`: it is a compatibility
wrapper. Earlier modular sections and the separate bibliography are in Git history.

## 4. Check and inspect the PDF

These examples use `python3`. In Windows PowerShell, replace it with `py -3`
(or `python` if that is how Python 3.12 or newer is installed). Git commands
work the same in PowerShell, Git Bash, macOS and Linux terminals.

From repository root:

```sh
python3 paper/latex/scripts/check_project.py
python3 paper/latex/scripts/build.py
```

The checker validates abstract length, citation keys, the single-file structure,
evidence hashes and embedded numerical blocks. The build helper uses Tectonic
when available, otherwise `latexmk` with XeLaTeX. Tectonic 0.17.0 is the tested
version; see [toolchain.json](paper/latex/toolchain.json). A local TeX distribution
needs standard `acmart`, its fonts, TikZ and PGFPlots. No research Python packages
are required for source checks/builds.

Review `paper/latex/build/main.pdf`, especially your edited pages, references,
tables and figures. Logs and compiler details are in that ignored build folder.
Do not adjust class margins/fonts to force the previous page count.

**Without a local compiler:** run the source checker and push your branch. Open
its commit's run in the
[TRETS paper LaTeX workflow](https://github.com/Markvsid/EAT_FPGA/actions/workflows/paper-latex.yml).
Download the `trets-paper` artifact for its PDF, logs and Overleaf ZIP. Review
that PDF before merging. A source-check pass alone is not a layout review.

The `--submission` check intentionally rejects the unfinished draft. Do not
remove truthful pending notes just to make it pass.

## 5. Commit, push and request review

Review and stage only intended changes:

```sh
git diff -- EAT_FPGA_Lite.tex
git diff --check
git status --short
git add EAT_FPGA_Lite.tex
git commit -m "Clarify training and checkpoint selection in paper"
git push -u origin paper/yourname-topic
```

Use your actual branch name and a message describing your edit. Stage supporting
documents/evidence by their specific filenames if intentionally changed. Avoid
`git add .`: the repository also contains hardware outputs and unrelated research
files. Do not commit compiler outputs, generated bibliography files, tools,
raw datasets or credentials.

Open a GitHub pull request from your branch into **`main`**. With an authenticated
GitHub CLI, this opens the creation page:

```sh
gh pr create --base main --head paper/yourname-topic --web
```

Alternatively, use GitHub's pull-request page. Describe the section changed, why,
the evidence for any new claim, and the checks performed. Ask a partner to review
both the scientific claims and the PDF. Before merging, require the TRETS paper
LaTeX check to pass and resolve review comments/conflicts. This is the recommended
group workflow, not a branch-protection setting created by this document.

After the pull request merges, update your local main before starting another task:

```sh
git switch main
git pull --ff-only origin main
```

Create a new branch from that updated main for the next task.

## 6. Incorporate a partner's changes without losing yours

If your writing branch is still active when another pull request merges, commit
your work, stay on your branch, and bring in the latest main:

```sh
git fetch origin
git merge origin/main
```

If Git reports conflicts, open each listed file, combine the intended changes
around `<<<<<<<`, `=======` and `>>>>>>>`, and remove the markers. Check the
scientific meaning, not just the syntax. Resolve numerical disagreements against
the frozen evidence and its source revision rather than automatically choosing
one side's values.

For a resolved manuscript conflict:

```sh
python3 paper/latex/scripts/check_project.py
python3 paper/latex/scripts/build.py
git add EAT_FPGA_Lite.tex
git commit -m "Merge main and resolve manuscript conflicts"
git push
```

Stage every other resolved file by its specific path before committing. If the
merge completed automatically, no additional conflict-resolution commit is needed;
check/build and push the resulting branch. Without a local compiler, inspect the
CI PDF before merging the pull request. Use `git merge --abort` to stop an
unresolved merge and coordinate with your partner. Do not force-push or replace
the whole file with your version to silence conflicts.

## 7. Preserve the current evidence boundaries

Software results, selected RTL simulations and OOC synthesis are available at
explicitly separated revisions. Synthesis resource fit is not routed timing.
The board-build script's 100 MHz default is a requested clock; that new flow is
recorded as unrun in Vivado. Measured FPGA latency, power/energy benefits and
full-test board accuracy remain unavailable at this handoff's baseline.

Useful writing tasks include reference/nearest-work verification, clearer methods
and arithmetic explanations, discussion of the cycle-model mismatch, and review
of limitations and figure accessibility. Hardware sections need the corresponding
new reports before they can claim measured results. Author order, affiliations,
CCS terms and final submission settings still need group agreement.

## 8. Move the accepted version into Overleaf

Designate one transfer coordinator. From a clean, current `main`, copy the
**entire** root `EAT_FPGA_Lite.tex` into Overleaf's `main.tex`, select **XeLaTeX**,
and recompile. Recompile from scratch if old bibliography output persists.
Record the transferred Git commit in the group's notes or an Overleaf history label.

An optional upload ZIP can be created with:

```sh
python3 paper/latex/scripts/package_overleaf.py
```

It is written to `paper/latex/build/EAT_FPGA_Lite_TRETS_Overleaf.zip`, with the
complete root source as `main.tex`. Pasting/uploading does not create automatic
Git synchronization; no live connection has been configured.

If partners edit Overleaf, coordinate an editing window. Download/copy its
`main.tex` into a temporary folder, review the diff against root
`EAT_FPGA_Lite.tex`, and return accepted edits through a Git branch/pull request.
Keep one accepted paper rather than two independently changing copies. The
Overleaf owner manages editor sharing separately; Git access does not grant it.

## Finish a writing session

- Push your branch and provide its pull-request link to the group.
- State which sections changed and whether source checks, compilation and visual
  review passed; identify unfinished or untested work.
- Identify reports/datasets/revisions supporting any new numerical claims.
- Record unresolved review questions and any Overleaf edits still awaiting a
  return to Git.
