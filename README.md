# Flexible Neutron Source study

Conference-paper draft and MCNP/PARTISN calculation workspace.

- [`paper/`](paper/): LaTeX source, bibliography, geometry figures and current PDF.
- [`fns_cluster/`](fns_cluster/): inputs, study scripts, Slurm workflow and handoff instructions.
- [Mesh previews](fns_cluster/keff/parameter_study/mesh_previews/mesh_comparison.png): coarse **168,981**, medium **308,385**, fine **849,873** cells.

The k-effective study contains **18 generated inputs**: three spatial meshes × 30/70/250 groups × S8/S16. Material interfaces and geometry stay fixed. No transport runs or results are included. Leakage settings are saved; that study waits for the selected k-effective discretization.

## Run on the cluster

Clone the repository, place your installed `partisn_ln` executable in `fns_cluster/`, and configure any required account, partition and module loads as described in the [study instructions](fns_cluster/keff/parameter_study/README.txt). The solver request is **112 ranks, one node, 8 hours, 64 GB**. The supplied `endf8_ss` library must be available locally.

```sh
cd fns_cluster
python3 keff/parameter_study/scripts/submit.py --pilot --submit
# After checking the pilot output:
python3 keff/parameter_study/scripts/submit.py --remaining --collect-after --submit
```

The second command queues the remaining cases and automatic collection. To collect manually:

```sh
python3 keff/parameter_study/scripts/collect.py
```

The collector writes CSV tables, parsing evidence, figures and a report in `results/run_001/` under the study directory. Check provisional convergence flags before using results. NumPy and Matplotlib are needed for generation, rendering and plotting. See `fns_cluster/HANDOFF.txt` and `paper/HANDOFF.txt` for the internal manuscript workflow.

For source regeneration and offline tests:

```sh
python3 keff/parameter_study/scripts/generate.py
python3 keff/parameter_study/scripts/render_meshes.py
python3 -m unittest discover -s tests -v
```

Keep subsequent internal results and manuscript revisions in the approved LANL environment. Remove the external remote from the internal working clone before adding that work (`git remote remove origin`); configure an internal repository separately. Ignore rules are not access controls.
