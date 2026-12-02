FNS CONFERENCE-PAPER CLUSTER WORKSPACE

Purpose: perform the eigenvalue study, select a common model, study leakage
solver controls, and compare MCNP/PARTISN leakage moments and Feynman-Y.
Read HANDOFF.txt before implementing scripts. No transport results are included.

DIRECTORY MAP
  templates/
    mcnp/m0_original/input.inp        Original cylindrical reference
    mcnp/m1_homogenized/input.inp     Full model with homogeneous U-Al prisms
    mcnp/m2_reduced/input.inp         Reduced prism model with concrete pedestal
    partisn/d2_reduced/input.inp      Matching Cartesian geometry/material seed
  keff/
    parameter_study/                 Generate, run, collect and plot PARTISN cases
    selected_model/
      partisn/                      Promote the selected PARTISN case here
      mcnp_original/                M0 eigenvalue input
      mcnp_homogenized/             M1 eigenvalue input
      mcnp_reduced/                 M2 eigenvalue input
      results/                     Final four-model comparison
      plots/
  leakage/
    parameter_study/                 EFACT, maximum step, caps and tolerances
    selected_model/
      mcnp_master/                  One analog SF/PTRAC acquisition for all gates
      partisn_single_gate/          Initial 1000-shake calculation
      partisn_feynman_y/            Gate sweep using the same selected settings
      results/                     Single-gate checkpoint and unified profile
      plots/
  tools/                            Geometry builder, reader and verification
  provenance/                       Source hashes and geometry/material checks

There are exactly TWO study directories under leakage: parameter_study and
selected_model. The Feynman-Y gate sweep lives inside selected_model.

CURRENT STATE
The three MCNP templates are eigenvalue decks, retaining their source controls
and data suffixes. Their local nuclear-data bindings and run lengths must be
checked. D2 is newly matched to M2 including the 30.48 cm concrete pedestal;
its geometry/material checks pass, but it has NOT been run in PARTISN.
D2 starts at 30 groups, S8 and one fine cell per coarse interval. This is a
CANDIDATE, not an established optimum. Its LIBNAME is an intentional placeholder.
Selection manifests remain unselected. All CSV files contain headers only.
Leakage source/PTRAC and moment inputs, scheduler scripts, sweep generation,
solver-output parsing and plotting are to be implemented internally as specified.

FIRST STEPS ON THE CLUSTER
1. Unzip into a new project directory. Optionally initialize Git locally.
2. Put the separately supplied LaTeX package in a sibling paper/ directory.
3. Configure the installed executables, launcher, nuclear data and isotope IDs.
4. Run: python tools/verify_geometry.py  (requires numpy)
5. Follow HANDOFF.txt, beginning with keff/parameter_study/README.txt.

No cluster paths, account, partition, executable command, or remote Git URL
is assumed. No scheduler submissions or MCNP/PARTISN calculations were made.
Keep subsequent results and internal processing in the approved environment.
The .gitignore only keeps bulky solver artifacts out of Git; it is not an
access-control or release mechanism.
