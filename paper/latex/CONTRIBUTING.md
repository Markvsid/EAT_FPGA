# Research group paper editing

Edit [EAT_FPGA_Lite.tex](../../EAT_FPGA_Lite.tex) in
<https://github.com/Markvsid/EAT_FPGA>. It is the only canonical manuscript.
[The root guide](../../PAPER_README.md) describes current evidence and remaining
work. Its embedded bibliography and plots make the file suitable for pasting
into Overleaf without extra uploads.

For the full setup-to-review walkthrough, including Windows commands and
conflict recovery, use the
[root collaboration handoff](../../PAPER_COLLABORATION_HANDOFF.md).

## Edit through Git

1. Obtain repository write access from its owner, or use a fork and pull request.
   This manuscript update does not change collaborator permissions.
2. Pull main and create a writing branch:

   ```sh
   git switch main
   git pull --ff-only origin main
   git switch -c paper/describe-your-change
   ```

3. Coordinate section ownership before editing the root file. Keep paragraphs
   wrapped and use labels/cross-references/citation keys. Edit BibTeX records in
   the embedded `filecontents*` block. Do not manually alter marked evidence
   blocks without updating their source snapshots and generators.
4. Check and compile with the commands in the root guide. Inspect the PDF.
5. Commit and push specific changes, then open a pull request:

   ```sh
   git add EAT_FPGA_Lite.tex
   git commit -m "Revise paper introduction"
   git push -u origin paper/describe-your-change
   ```

Review scientific claims and provenance before merging. Resolve conflicts rather
than force-pushing over a collaborator. Commit compiler outputs only through the
normal CI artifact mechanism; `.aux`, `.bbl`, generated `.bib`, logs and ZIPs
are not manuscript source.

## Manual Overleaf transfer

The agreed workflow is Git-first while drafting, then paste the entire root file
into the existing Overleaf project's `main.tex`. Select XeLaTeX and recompile.
A generated upload ZIP is also available, but neither pasting nor ZIP upload
creates a GitHub connection. No live Overleaf project or sharing settings have
been changed by this work.

The project owner can use Share to invite agreed groupmates as Editors, subject
to their account's allowance. Authorship order and editor access are separate.
Do not publish a broad editor link when named collaborators are intended.

If groupmates later edit Overleaf, designate one synchronization maintainer:

1. Start from the latest accepted Git snapshot and coordinate the editing window.
2. Copy/download the edited `main.tex` into a temporary directory.
3. Review its diff against root `EAT_FPGA_Lite.tex` on a writing branch, then copy
   accepted changes into the root file. Do not replace frozen evidence or copy
   generated bibliography/compiler files back into Git.
4. Run the checks/build, commit with agreed contributor attribution, and merge.
5. Update Overleaf from that merged root file before beginning another session.

Overleaf Git/GitHub integration is optional and has not been configured. If it is
added later, map the root manuscript to Overleaf `main.tex` and document explicit
pull/push ownership. Do not upload the entire research repository to Overleaf.
