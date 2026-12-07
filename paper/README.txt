FNS CONFERENCE PAPER

Main file: fns_report.tex. The LaTeX source, bibliography, required ANS class
and style, rendered figures and current draft PDF are included.

Build from this directory with ./build.sh, or:
  pdflatex fns_report.tex
  bibtex fns_report
  pdflatex fns_report.tex
  pdflatex fns_report.tex
Tectonic is also supported by build.sh. No geometry-generation tools are
needed to compile: the figures and material tables are already included.

Authors: Cade Abbott, Austin Williams, Jawad Moussa, Sandra Bogetic.
Abbott, Williams and Bogetic: University of Tennessee, Nuclear Engineering.
Moussa: Los Alamos National Laboratory.

The introduction, background and model preparation are drafted. Results
remain unfilled. See HANDOFF.txt for where to insert internally generated
results. Development audits and rendering tools are kept in the local
development workspace, outside this repository.

ANS Transactions template source:
https://www.ans.org/pubs/transactions/
https://www.ans.org/file/474/ANS_Trans_template_7_3_2018.zip
The supplied anstrans.cls and ans.bst are unchanged. The abstract and paper
length follow the project draft; verify conference requirements separately.

The reduced MCNP input is ../fns_cluster/templates/mcnp/m2_reduced/input.inp.
It includes the 30.48 cm concrete pedestal and 7.62 cm steel base beneath
the shield footprint. The surrounding room and lower concrete floor are
removed. The full local loading contains 2360 fuel elements; this is not
silently replaced by the dissertation's 2332-element measurement loading.
