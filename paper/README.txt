FNS CONFERENCE PAPER DRAFT

Open fns_report.tex. See HANDOFF.txt for the cluster-to-paper result mapping. The introduction, background, and geometry preparation are written
as prose, with two generated figures, a conservation derivation, and an
appendix of isotopic compositions. Background is written with verified
references to Pal, Bell, Feynman/de Hoffmann/Serber, Munoz-Cobo et al.,
Pazsit and Pal, and the PARTISN development and benchmarking literature.
Geometry Preparation and Nuclear Data and Numerical Methods are grouped
under Model Preparation. The later methods, results, discussion, and
future-work sections retain the previous outline.
Transport results are still unfilled. The outline banner has been removed.

AUTHORS
Cade Abbott; Austin Williams; Jawad Moussa; Sandra Bogetic.
Cade Abbott, Austin Williams, Sandra Bogetic: University of Tennessee,
Department of Nuclear Engineering.
Jawad Moussa: Los Alamos National Laboratory.
Author names reflect the user's corrected spellings. Academic
titles are omitted from the publication-style author line. Add a verified
corresponding-author email and any required postal address when available.
Austin Williams is credited for supplying the original FNS MCNP model.

TEMPLATE PROVENANCE
Official ANS Transactions author page:
https://www.ans.org/pubs/transactions/
Official LaTeX download linked there, retrieved December 1, 2026:
https://www.ans.org/file/474/ANS_Trans_template_7_3_2018.zip
Included anstrans.cls and ans.bst are unchanged from that archive.
The official archive is retained in vendor/ for provenance.

The supplied one-page PDF uses the ANS Transactions summary layout: a centered
title and author block, two columns, Times-style body text, unnumbered bold
capital section headings, Roman table numbers, and numbered references.
The official anstrans class is the corresponding LaTeX template family.
The older LaTeX distribution and newer Word/PDF example are not identical
in every detail; no publisher DOI placeholder is included in this draft.

FORMAT NOTES
An abstract is added because it was explicitly requested. The official
Transactions guidelines instead start with INTRODUCTION and specify a
four-page maximum for actual Transactions submissions. That publication
limit is not assumed to be the class report limit. This outline includes
drafting directions and a substantial future-work section; confirm the
course-specific length requirement before expanding or compressing it.
The supplied sample text and submission directions were treated as format
reference material, not instructions to submit a report or contact anyone.

BUILD
From this directory, run ./build.sh or use either:
  tectonic fns_report.tex
or a normal TeX Live/MacTeX installation:
  pdflatex fns_report.tex
  bibtex fns_report
  pdflatex fns_report.tex
  pdflatex fns_report.tex
The class creates the title automatically; do not add another maketitle.
The included ZIP may be imported into a LaTeX editor; set fns_report.tex as
the main file. Tectonic may need access to its package bundle on a first run.

CONTENT AND EVIDENCE
The introduction uses Austin Williams's supplied December 2026 dissertation
for facility background. Numerical geometry, loading, and materials are
read from the local MCNP inputs. The two figures are newly rendered from
those cards; no dissertation figure is reproduced. The input-card values
take precedence for this particular local model where the dissertation
differs. model_audit/provenance_notes.txt records the fuel-length, concrete-depth,
and loading differences outside the paper. No transport outputs or keff values have been imported.
It uses PARTISN and SENSMG as the code spellings and interprets the proposed
"AMB" source as AmBe, marked for confirmation in the outline.
The geometry audit confirms outer-volume and isotope-inventory conservation.
Transport comparisons remain planned; the abstract claims no
observed agreement, convergence, speedup, or successful moment validation.
The author's earlier hybrid-method paper is a reference to add, not a
fabricated citation or a claim that its exact implementation was inspected.

COMPLETION ORDER
See HANDOFF.txt and the separate fns_cluster package for the revised workflow.
1. Confirm course length, exact code/library versions, and references.
2. Bind local data and run the pedestal-only M2 and matching D2;
   the matching D2 template is in the separate fns_cluster package.
   The supplied figures and inventory audit establish geometry, not transport.
3. Populate keff, geometry differences, uncertainty, and timing results.
4. Add spatial, energy, and angular convergence evidence and run metadata.
5. Define the source-event process, leakage boundary, and time-gate statistics.
6. Add EFACT, tolerance, cap-hit, and moment convergence/runtime studies.
7. Populate the single-gate comparison. Add a full profile only if supported.
8. Replace drafting directions with prose; revise abstract and conclusions
   to reflect actual outcomes; add acknowledgments and verified references.

HANDOFF
The editable files are suitable for continuing the report in the user's
approved working environment. The instructor/email-versus-Canvas route and
any LANL release requirements remain to be resolved by the user with the
appropriate contacts. This draft does not assume that a private email or a
professor's affiliation substitutes for required review. Nothing was emailed,
uploaded to Canvas, or submitted for release.

GEOMETRY AUDIT AND NEW REDUCED MODEL
The reduced model models/FNS_squgs_trimmed_with_concrete.inp includes the
30.48 cm concrete pedestal and 7.62 cm steel plate, cropped laterally to the
steel shield footprint. The lower concrete floor and surrounding room air
are removed. Its bounding box is x=[-29.67,116.03], y=[-39.37,116.03],
z=[-29.67,110.95] cm. Figure 1 shows the three models on common axes above
and matching cassette close-ups below. Both figures distinguish natural uranium
(gold) from homogenized U-Al (dark orange) with separate legend entries.
No MCNP or PARTISN calculation was run for the revised reduced model.
Original workspace inputs were not modified.

To reproduce the audit, derivative input, tables, and figures:
  python model_audit/prepare_geometry.py --workspace /path/to/Dissertation
Requires numpy and matplotlib. The source decks must exist under that
workspace at FNS_squgs.inp and fns_simple/output/reference/FNS_slugs.inp.
The JSON audit records their SHA-256 hashes and the numerical checks.
The original input decks are not required to compile the report; the
rendered figures and generated material tables are already included.

Verified replacement: 2.251016390650005 cm square side, 10.16 cm length,
16.22002023657197 g/cm3 density. Volume and per-isotope inventories agree
within 6e-15 relative across the distinct input element surfaces.
The full local loading has 46 full, 22 partial, 5 polyethylene, and 2 air
cassettes: 2360 fuel elements. The dissertation's 2332-slug measurement
configuration is not silently substituted for this local loading.

RESULTS ORGANIZATION
Eigenvalue results proceed from the discretization/cost study to selected
settings and the final M0/M1/M2/D2 table. Leakage results proceed from
time-step/iteration studies to selected controls, the 1000-shake checkpoint
and a combined moments/Feynman-Y comparison when available. A separate
Feynman-Y results section is not required. No parameter choice or result
is asserted to be optimal before the internal analyses.
