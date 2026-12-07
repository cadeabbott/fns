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

Retain MCNP's final k-effective estimate **and its standard deviation** from `outp`. Compare against D2 using compatible physics and record which solver-reported timing is used. The PARTISN post-processor does not parse these MCNP runs.

The MPI count includes MCNP's manager rank, normally leaving 111 transport workers. `tasks 1` specifies one OpenMP thread per rank, not the MPI process count. See the [MCNP execution documentation](https://mcnp.lanl.gov/pdf_files/TechReport_2024_LANL_LA-UR-24-24602Rev.1_KuleszaAdamsEtAl.pdf#page=249) and [kinetics-option documentation](https://mcnp.lanl.gov/pdf_files/TechReport_2010_LANL_LA-UR-10-01700_Kiedrowski.pdf#page=4).
