# K-effective study

## Files to read

- `generate.py`: study settings at the top; reads the template, computes subdivisions, and writes the inputs.
- `run.sbatch`: resource request, case ordering, and the `srun` command.
- `postprocess.py`: reads completion status and the two PARTISN output lines, writes the CSV, then plots it.

## Inputs

These inputs use the revised measurement loading, He-3 surrogate, and air-filled R3 source slot. See [model notes](../../MODEL_NOTES.md). Use a fresh run label such as `measurement_001` for the new geometry.

Three meshes × 30/70/250 groups × S8/S16 = 18 cases.

| Mesh | Fine dimensions | Cells |
|---|---|---:|
| Coarse | 69 × 79 × 35 | 190,785 |
| Medium | 77 × 89 × 47 | 322,091 |
| Fine | 109 × 113 × 70 | 862,190 |

The template is `../../templates/partisn/d2_reduced/input.inp`. It supplies all geometry, material, nuclear-data and solver cards. Generation changes only the header/title, mesh subdivisions, group count and S_N order. Medium divides material intervals to at most 5.08 cm. Fine refines these to at most 2.54 cm and bisects full transverse fuel intervals. Material boundaries stay fixed.

```bash
python3 generate.py
```

This rewrites `cases/*/input.inp` but does not touch existing raw runs. With the supplied settings, it reproduces all 18 committed inputs exactly.

## Submit

Place the executable at `../../partisn_ln` and add any required module loads to `run.sbatch`. Run from this directory:

```bash
sbatch run.sbatch measurement_001
```

Every case requests 112 ranks on one exclusive node, all available node memory (`--mem=0`), and 8 hours. This removes the 64-GB cap that affected the earlier fine/250-group jobs. See the [Slurm memory option](https://slurm.schedmd.com/sbatch.html#OPT_mem). One case runs at a time by default. To allow three full-node jobs at once:

```bash
sbatch --array=0-17%3 run.sbatch measurement_001
```

Pass any required `--account` and `--partition` options before `run.sbatch`. For a single 30-minute pilot:

```bash
sbatch --array=0 --time=00:30:00 run.sbatch pilot_001
```

Indices follow coarse, medium, fine; within each mesh, 30, 70, 250 groups; within each group, S8 then S16. Outputs are in `cases/<case>/raw/<label>/`. The job saves its input, solver output and exit code. There is no wall-time tracking. Existing run directories cause submission tasks to stop rather than overwrite data; use a fresh label when rerunning.

## Rerun the fine 250-group cases

For just `fine_g250_s08` and `fine_g250_s16`:

```bash
sbatch rerun_fine_250.sbatch measurement_001
```

Each task requests an exclusive node, 112 ranks, 8 hours, and **all available node memory** (`--mem=0`) as in the main study script. The two cases run sequentially. Add the same required module loads as in `run.sbatch`, and pass any required account/partition options to `sbatch`.

This script intentionally reuses each case's named raw directory (`raw/measurement_001/` in this example; the legacy default without an argument is `raw/run_001/`), refreshes its input snapshot, and overwrites console output and exit status. It does not clean solver files; PARTISN overwrites its outputs. Only run it after the previous jobs for these cases have stopped. After both reruns finish, collect the same run label normally to update the CSV and plots alongside the other 16 cases.

## Collect

After all jobs finish:

```bash
python3 postprocess.py --attempt measurement_001
```

`results/measurement_001/summary.csv` contains only `case,keff,runtime_seconds`. The parser reads:

```text
summary integral-k-eff = ...
PARTISN solver iteration time = ... seconds
```

Missing, failed, changed-input or ambiguous cases have blank CSV values and an explanation printed to the terminal. A missing/conflicting timer leaves runtime blank. Review final numerical convergence in the solver output before using results. Exit status alone does not establish convergence.

The two plots, `keff` and `runtime_seconds`, show spatial mesh on the horizontal axis, using the existing group colors and solid S8/dashed S16 curves. Both are saved as PNG/PDF. Use `--no-plots` to save only the CSV. All plot formatting is together in `make_plots()`.

Earlier runs with `run.json` can still be collected using their existing label, for example `--attempt keff_001`. Before pulling changes that remove the old `scripts/` workflow, let its queued solver and collection jobs finish. Existing raw data is preserved. Post-processing is now manual.
