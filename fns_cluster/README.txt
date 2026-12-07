FNS CALCULATION WORKSPACE

Start with keff/parameter_study/README.txt. It contains exact generation,
Slurm submission, pilot, collection and rerun commands for 18 PARTISN cases.
Read HANDOFF.txt for the full calculation-to-paper workflow.

  templates/             Original M0, homogenized M1, reduced M2, matching D2
  keff/parameter_study/   Generated inputs, scripts, Slurm files, mesh previews
  keff/selected_model/    Destination for the eventual selected case and MCNP comparisons
  leakage/               Saved controls and future study plan; deferred
  tools/                 Model-specific geometry builder/readers/checker
  tests/                 Offline workflow tests using synthetic outputs only
  provenance/            Input hashes, geometry checks and implementation sources

Place the installed executable at ./partisn_ln, beside keff/ and leakage/.
The supplied library path and aliases must be available on the cluster.
No executable, nuclear-data library, measured data or transport results are
included. All 18 cases are generated, not executed. Nothing is selected yet.
The reduced geometry includes only the 30.48 cm concrete pedestal below the
7.62 cm steel base, with the full steel shield and cassette loading.

Python generation/rendering/postprocessing needs NumPy and Matplotlib.
Python 3.6: NumPy 1.19.5 and Matplotlib 3.3.4 (see requirements.txt).
Slurm launch/timing uses Python's standard library; configure site modules in
keff/parameter_study/slurm/site_env.sh. requests are 112 ranks/1 node/8 hours/64G.
Account/partition may be set in resources.json or passed to submit.py.

Keep subsequent results and internal processing in the approved environment.
Git ignore rules avoid bulky run artifacts, not unauthorized publication.
The sibling paper/ directory contains the manuscript and handoff instructions.
