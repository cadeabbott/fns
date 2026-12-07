# Selected-model comparison

| Folder | Model |
|---|---|
| `M0/` | Original MCNP geometry with cylindrical uranium and aluminum cladding |
| `M1/` | Full MCNP geometry with homogenized square U–Al fuel elements |
| `M2/` | Reduced MCNP geometry with homogenized fuel, steel base and 30.48-cm concrete pedestal |
| `D2/` | Reserved for the PARTISN case selected after the discretization study |

M2 is the MCNP reference on the same physical domain as the PARTISN parameter study. M0–M1 measures the effect of fuel homogenization; M1–M2 measures domain reduction. Compare D2 with M2 when selecting deterministic settings.

## MCNP inputs

The inputs are copied from the corresponding `../../templates/mcnp/` decks. Only the title and removal of `KOPTS KINETICS=YES PRECURSOR=YES` differ: these runs compute k-effective without the additional kinetics/precursor estimates. Geometry, material cards, `.00c` library identifiers and starting-source points are preserved.

All three use:

```text
kcode 10000 1.0 100 10100
mode n
```

That requests 10,000 source neutrons per cycle, an initial k guess of 1.0, 100 inactive cycles and 10,100 total cycles (10,000 active cycles; nominally 100 million active histories). These are inherited run controls, not a demonstrated source-convergence or precision target. Inspect the source convergence and final MCNP statistical checks before using the reference values.

Both codes use ENDF/B-VIII.0 data at room temperature. The supplied MCNP decks intentionally contain no `MT` thermal-scattering cards: bound-atom S(alpha,beta) treatment is omitted to match the PARTISN configuration used for this comparison. This shared approximation is expected to affect comparisons with experimental measurements. PARTISN uses the LANL 30-, 70-, and 250-group structures, with Bondarenko self-shielding enabled by `SSHIELD=1`. MCNP must resolve the `.00c` tables through its installed data directory (`DATAPATH`/`xsdir`); the PARTISN `gendir.ss` is not an MCNP data directory.

## Run M0, M1 and M2

The script loads `module load mcnp6` and runs the confirmed `mcnp6.mpi` executable on PATH. Its executable setting is near the top; `MCNP_EXE` can override it for a different installation. Increasing `--cpus-per-task` alone is not equivalent to launching MPI ranks.

From this directory:

```bash
sbatch run_mcnp.sbatch run_001
```

This submits three array tasks: 0 = M0, 1 = M1, 2 = M2. **Each simulation gets one node, 112 MPI ranks, 64 GB, and 8 hours.** All three may run concurrently if resources permit (three nodes total). To limit this to one simulation at a time:

```bash
sbatch --array=0-2%1 run_mcnp.sbatch run_001
```

Pass any required `--account` and `--partition` options before the script name. A short single-model pilot can be submitted with:

```bash
sbatch --array=2 --time=00:30:00 run_mcnp.sbatch pilot_001
```

This changes the time request only, not the number of histories; a pilot stopped at the time limit is not a completed reference calculation.

Outputs go under `M0/raw/run_001/`, `M1/raw/run_001/`, and `M2/raw/run_001/`. Each contains the input snapshot, `outp`, `runtpe`, console output and exit status. Existing run folders are never overwritten. Use a fresh label for a rerun. All raw outputs and Slurm logs remain Git-ignored.

## Collect the results

After the jobs finish, run from this directory:

```bash
python3 postprocess.py --attempt run_001
```

This writes `results/run_001/summary.csv` with only:

```text
case,keff,standard_deviation,runtime_seconds
```

The script reads the final combined collision/absorption/track-length estimate and its one-standard-deviation uncertainty from each `outp`. Runtime is the last `computer time = ... minutes` entry, converted to seconds (an explicitly seconds-valued entry is also accepted). This MCNP computer-time measure is not automatically comparable to PARTISN's solver iteration time, especially for MPI runs; establish equivalent timing definitions before reporting speedup. It is not a Slurm elapsed-time measurement.

Missing or failed runs have blank numeric fields and a terminal message. A zero exit code alone is insufficient: the script also checks for lost-particle/failure diagnostics and completion of the requested KCODE cycle count. A missing runtime leaves just that field blank. Review MCNP source-convergence and statistical checks separately. Python 3.6.15 is supported; no extra packages are needed. CSVs stay Git-ignored.

## Geometry correction

Cell 381 in the empty-cassette universe uses `(-21:-41) #380`. The parentheses apply the foil-placeholder exclusion to both air blocks. The previous `-21:-41 #380` overlapped cell 380 inside surface 21. This correction is applied to M0, M1, M2 and their templates; both overlapping cells already used the same air material and density, so it changes no intended material inventory or dimensions.

Local Boolean-cell checks cover the surrounding geometry and each cassette universe, with near-surface probes and cylinder-side/end-cap probes. Exact decimal checks verify shared slab interfaces and the 5-by-5-by-3 lattice envelope. These checks do not replace MCNP particle tracking. If a corrected pilot still loses particles, inspect its first lost-particle message, surface, direction and lattice location rather than raising the lost-particle limit.

To rerun after pulling the correction, use a new label, for example `sbatch run_mcnp.sbatch run_002`. Pulling does not modify input snapshots in existing raw run folders.

The MPI count includes MCNP's manager rank, normally leaving 111 transport workers. `tasks 1` specifies one OpenMP thread per rank, not the MPI process count. See the [MCNP execution documentation](https://mcnp.lanl.gov/pdf_files/TechReport_2024_LANL_LA-UR-24-24602Rev.1_KuleszaAdamsEtAl.pdf#page=249) and [kinetics-option documentation](https://mcnp.lanl.gov/pdf_files/TechReport_2010_LANL_LA-UR-10-01700_Kiedrowski.pdf#page=4).
