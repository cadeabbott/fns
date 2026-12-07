# K-effective study

Three meshes × 30/70/250 groups × S8/S16 = 18 cases. The geometry, material assignments and coarse material-interface planes remain fixed.

| Mesh | Fine dimensions | Cells |
|---|---|---:|
| Coarse | 69 × 79 × 31 | 168,981 |
| Medium | 77 × 89 × 45 | 308,385 |
| Fine | 109 × 113 × 69 | 849,873 |

`generate.py` reads `../../templates/partisn/d2_reduced/input.inp`. Medium splits intervals to at most 5.08 cm. Fine further subdivides those intervals to at most 2.54 cm and bisects full transverse fuel intervals. All profiles remain below one million cells. Study controls are constants at the top of that script. The generator rewrites changed `cases/*/input.inp` files but never touches `raw/` runs. With unchanged settings, generation reproduces the committed inputs exactly.

## Submit

Run these commands from this directory. Put the executable at `../../partisn_ln`, and add any required module loads directly to `run.sbatch`.

```bash
python3 generate.py
sbatch run.sbatch run_001
```

This submits one array with 18 tasks. Each task requests **112 ranks, one node, 64 GB, 8 hours** and invokes `srun ./partisn_ln input.inp`. The default concurrency is one case at a time. To allow three independent full-node cases at once:

```bash
sbatch --array=0-17%3 run.sbatch run_001
```

If required, add `--account=YOUR_ACCOUNT --partition=YOUR_PARTITION` before `run.sbatch`. To test only the first case:

```bash
sbatch --array=0 --time=00:30:00 run.sbatch pilot_001
```

Array indices follow coarse, medium, fine; within each mesh, groups 30, 70, 250; within each group, S8 then S16. A full study after the pilot should use a different label, such as `run_001`.

Outputs go to `cases/<case>/raw/<label>/`. Each directory contains its input snapshot, solver outputs, `exit_code.txt` and `wall_seconds.txt`. Existing run directories are never overwritten. Slurm writes its scheduler log as `slurm-<array>_<task>.out` here. A timed-out/interrupted task may lack an exit-status file; the collector flags it as incomplete.

## Collect after completion

```bash
python3 postprocess.py --attempt run_001
# Without plotting dependencies:
python3 postprocess.py --attempt run_001 --no-plots
```

Files are written under `results/run_001/`:

- `summary.csv`: integral k-effective, solver iteration seconds, wall time, mesh dimensions and status for every case.
- `pairwise_differences.csv`: changes with one discretization parameter varied at a time.
- `mesh_convergence`, `energy_and_cost`, `solver_iteration_time`: PNG/PDF figures when sufficient data are available.
- `report.md`: summary table and figures.

The parser recognizes `summary integral-k-eff` and `PARTISN solver iteration time = 99.093 seconds`; its patterns are at the top of `postprocess.py`. It excludes failed, incomplete, ambiguous or changed-input runs from comparisons. Check solver convergence before using parsed results. The finest 250-group S16 case is a comparison anchor, not an exact solution or an automatically selected optimum. Differences are not uncertainty estimates. Solver iteration time and launcher wall time are separate quantities; the latter is recorded to whole seconds by the batch script.

## Updating an existing clone

**Let jobs submitted with the old workflow, including any queued collection job, finish before pulling this restructuring.** They depend on scripts removed by this update.

Afterward, pull from the repository root or this directory:

```bash
git pull --ff-only https://github.com/cadeabbott/fns.git main
```

Existing input paths and `cases/*/raw/<label>/` directories are unchanged. `postprocess.py --attempt keff_001` also reads old runs with `run.json`. There is no need to regenerate unchanged inputs. The old `scripts/submit.py`, `scripts/collect.py`, manifests, resource configuration and submission wrapper are replaced by the three files here. Collection is now manual.
