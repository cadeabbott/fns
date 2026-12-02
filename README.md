# Flexible Neutron Source study

LaTeX conference-paper draft and calculation workspace for MCNP/PARTISN eigenvalue and neutron leakage-moment comparisons.

## Contents

- `paper/`: LaTeX source, bibliography, ANS template, geometry figures, and manuscript handoff instructions.
- `fns_cluster/`: three MCNP eigenvalue templates, a matching PARTISN geometry/material seed, parameter-study folders, and internal implementation instructions.

Read `paper/HANDOFF.txt` and `fns_cluster/HANDOFF.txt` before continuing the study. Transport results are not included. Selection records are unselected, and result tables contain headers only. The PARTISN library binding is a placeholder; leakage inputs and study scripts remain to be implemented.

## Start

```sh
git clone https://github.com/cadeabbott/fns.git
cd fns
python3 fns_cluster/tools/verify_geometry.py
cd paper
./build.sh
```

The geometry check requires NumPy. See `paper/README.txt` for LaTeX dependencies and `fns_cluster/README.txt` for calculation setup.

The reduced models include the 30.48 cm concrete pedestal. Geometry/material checks do not establish transport agreement.

Keep subsequent internal results and manuscript revisions in the approved LANL environment. If using this clone as an internal working copy, remove this external remote before adding internal work:

```sh
git remote remove origin
```

An internal repository can then be configured separately. `.gitignore` does not control access or authorize release.
