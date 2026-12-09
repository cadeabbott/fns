# Flexible Neutron Source study

- `paper/main.tex`: the complete paper for internal Overleaf, with tables inline. Figures and references are separate.
- `fns_cluster/templates/`: the three MCNP reference inputs and prepared PARTISN template.
- `fns_cluster/keff/parameter_study/`: 18 inputs, mesh previews, and the three workflow files below.
- `fns_cluster/keff/selected_model/`: M0/M1/M2 MCNP reference runs and a place for the selected D2 input.
- `fns_cluster/leakage/`: saved controls for the later leakage study.

The inputs use the revised measurement loading: only the black center column is flipped, four detector channels contain the He-3 surrogate, and the removed R8 slug is replaced by air. See [geometry and homogenization notes](fns_cluster/MODEL_NOTES.md). Use a new label such as `measurement_001` for these calculations; older runs describe a different configuration.

## Run the MCNP references

The script loads `mcnp6` and uses `mcnp6.mpi`. From the repository root:

```bash
cd fns_cluster/keff/selected_model
sbatch run_mcnp.sbatch run_001

# After the reference runs finish:
python3 postprocess.py --attempt run_001
```

This queues M0, M1 and M2 with **112 ranks per simulation**. See the [reference-run instructions](fns_cluster/keff/selected_model/README.md). D2 is reserved until its settings are selected. The MCNP collector writes `results/run_001/summary.csv` with case, keff, standard deviation and MCNP computer time in seconds. Failed runs remain blank.

## Run the k-effective study

Place `partisn_ln` in `fns_cluster/`. Add required module loads to `run.sbatch` and supply an account/partition to `sbatch` if your cluster requires them.

```bash
cd fns_cluster/keff/parameter_study
python3 generate.py
sbatch run.sbatch run_001

# After all cases finish:
python3 postprocess.py --attempt run_001
```

Each array task gets **112 ranks, one node, 64 GB and 8 hours**. The default runs one case at a time. Use a new run label for a repeat study.

The output is `results/run_001/summary.csv`, with exactly:

```text
case,keff,runtime_seconds
```

Runtime is the **PARTISN solver iteration time**. The collector also creates two basic plots, `keff` and `runtime_seconds`, in PNG/PDF format. It does not generate a report or LaTeX tables. Write the discussion and tables directly in `paper/main.tex` internally.

The scripts support Python 3.6.15. Generation and CSV collection need only the standard library. Plots require Matplotlib; compatible versions are in `fns_cluster/requirements.txt`. Use `--no-plots` for CSV only.

[Study instructions](fns_cluster/keff/parameter_study/README.md) · [Overleaf instructions](paper/README.md) · [Mesh comparison](fns_cluster/keff/parameter_study/mesh_previews/mesh_comparison.png)

No transport results are included. Raw results, CSVs, result figures and Slurm logs are Git-ignored. Development tests and audits are kept outside this repository locally. Keep internal results and manuscript edits in the approved environment. Ordinary pushes from the cluster clone can be disabled while keeping pulls available:

```bash
git remote set-url --push origin DISABLED
```
