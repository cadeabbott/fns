# Overleaf paper

Upload this directory to the internal Overleaf project. Select **main.tex** as the main document and **pdfLaTeX** as the compiler.

- `main.tex`: the entire paper, including all sections, appendices and tables.
- `references.bib`: references.
- `figures/`: figures; add result figures here when ready.
- `anstrans.cls` and `ans.bst`: required ANS formatting files.

Edit results and tables directly in `main.tex`. There are no section includes, generated table directories or build scripts. The draft contains placeholders for the internal results.

K-effective results come from `../fns_cluster/keff/parameter_study/results/<run>/summary.csv`, with columns `case,keff,runtime_seconds`. Runtime is PARTISN solver iteration time, not total job wall time. The two plots there are `keff` and `runtime_seconds`, each in PNG and PDF formats. Copy the desired PDF figures into `figures/` before including them in `main.tex`.

The ANS class and bibliography style originate from https://www.ans.org/file/474/ANS_Trans_template_7_3_2018.zip. Development audits and earlier paper versions are archived outside the repository in the local development workspace.
