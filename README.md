# Flexible Neutron Source study

The conference paper is in `paper/`. Calculation inputs and the cluster workflow are in `fns_cluster/`. No transport results are included.

The k-effective workflow has three files in `fns_cluster/keff/parameter_study/`:

- `generate.py`: creates the 18 inputs from the prepared PARTISN template.
- `run.sbatch`: runs one case per Slurm array task, with 112 ranks on one node, 64 GB and 8 hours.
- `postprocess.py`: collects integral k-effective and solver iteration time, then saves CSV tables, figures and a short report.

## Run

Place your executable at `fns_cluster/partisn_ln`. Add required module loads to `run.sbatch`, and pass your account/partition to `sbatch` if needed.

```bash
cd fns_cluster/keff/parameter_study
python3 generate.py
sbatch run.sbatch run_001
# Once the array has finished:
python3 postprocess.py --attempt run_001
```

The array runs all 18 cases, one at a time by default. Each case receives its own full-node allocation. Post-processing is a manual command after completion. Use a new run label for a repeat study.

[Study details and migration instructions](fns_cluster/keff/parameter_study/README.md) · [Mesh comparison](fns_cluster/keff/parameter_study/mesh_previews/mesh_comparison.png)

The four reference inputs are in `fns_cluster/templates/`: original MCNP, homogenized MCNP, reduced/homogenized MCNP, and matching PARTISN. The 18 generated inputs and mesh previews are also included. Leakage controls are saved in `fns_cluster/leakage/`; that study waits for selection of the k-effective discretization.

Python 3.6.15 is supported. Generation and CSV/report collection use the standard library; figures additionally need Matplotlib (3.3.4 on Python 3.6). `fns_cluster/requirements.txt` supplies compatible plotting dependencies. Use `--no-plots` to collect without them.

Raw outputs, collected results and Slurm logs are ignored by Git. Keep internal results and manuscript edits in the approved LANL environment. To keep pulling code while disabling ordinary pushes from the cluster clone:

```bash
git remote set-url --push origin DISABLED
```

Development tools, tests, geometry audits and provenance records are maintained separately in the local development workspace.
