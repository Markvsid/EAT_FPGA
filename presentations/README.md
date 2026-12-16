# KV260 results presentation

## Presentation for a first-time audience

Open [the introductory deck](introduction-2026-12-16/EAT_FPGA_Introduction_and_Results_2026-12-16.pptx).
It introduces the problem, the two classification tasks, how a Transformer works,
and the role of the FPGA before presenting measurements. It contains 14 main
slides and three appendix slides. Technical details and source links are in the
[speaker notes](introduction-2026-12-16/speaker_notes.md).

The numerical evidence is the same December 16 snapshot as the original deck.
Run `build_introduction.mjs` with the runtime variables below to regenerate it,
using a new `RESULTS_PPTX_NAME`. Its previews and validation records are under
`.build/introduction-2026-12-16/`.

## Original results-focused deck

Open [the editable PowerPoint](results-2026-12-16/EAT_FPGA_KV260_Results_2026-12-16.pptx).
The 13-slide deck presents the results through 16 December 2026 from main
revision `da1fcca`, with source links and explanations in every slide's notes.
[Speaker notes](results-2026-12-16/speaker_notes.md) are also available as Markdown.

Charts and tables remain editable. PowerPoint can edit their native objects.
The full board test results use seed 17 and build `0420fff`. SOM-rail energy
measurements use the older `395aaba` build and repeated fixtures. Preserve these
boundaries when editing or presenting. Whole-board energy remains outstanding.

## Updating the deck

For wording-only edits, edit the PPTX and speaker notes together. For a new
result snapshot, update `build_results.mjs` and the cited sources, then regenerate.
The builder reads numerical values from the archived JSON files rather than
embedding a second independent set of measured numbers.

The builder requires the supplied Codex presentation runtime (`@oai/artifact-tool`)
and Presentations skill. Run from the repository root after setting these
absolute environment paths to your installed runtime and skill:

```sh
export SKILL_DIR=/absolute/path/to/presentations/skill
export RUNTIME_NODE=/absolute/path/to/runtime/node/bin/node
export RUNTIME_NODE_MODULES=/absolute/path/to/runtime/node/node_modules
export RUNTIME_PYTHON=/absolute/path/to/runtime/python/bin/python3
export RESULTS_PPTX_NAME=EAT_FPGA_KV260_Results_revision2.pptx
"$RUNTIME_NODE" presentations/build_results.mjs
```

The finalizer checks native charts, tables, package structure and layout, and
refuses to overwrite an existing final PPTX. Review the rendered slides under
`.build/results-2026-12-16/` before using a regenerated deck. The scratch directory
is ignored by Git. Change the date, source revision and output folder in the
builder when presenting newer evidence.
