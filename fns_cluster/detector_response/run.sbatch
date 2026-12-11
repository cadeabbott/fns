#!/bin/bash
#SBATCH --job-name=fns-detector
#SBATCH --nodes=1
#SBATCH --ntasks=112
#SBATCH --cpus-per-task=1
#SBATCH --time=08:00:00
#SBATCH --exclusive
#SBATCH --mem=0
#SBATCH --output=detector-%j.log
set -euo pipefail
# Submit FROM detector_response: sbatch run.sbatch pilot pilot01
# Production after pilot review: sbatch run.sbatch prepared acquisition01
kind=${1:-pilot}
label=${2:-${kind}-${SLURM_JOB_ID:-local}}
case "$kind" in pilot|prepared) ;; *) echo 'Use pilot or prepared' >&2; exit 2;; esac
[[ "$label" =~ ^[A-Za-z0-9_.-]+$ && "$label" != . && "$label" != .. ]] || exit 2
root=${SLURM_SUBMIT_DIR:-$PWD}
[[ -f "$root/$kind/input.inp" && -f "$root/$kind/case.json" ]] || { echo 'Submit from detector_response' >&2; exit 2; }
mkdir -p "$root/raw"
run="$root/raw/$label"
mkdir "$run"  # Deliberately refuses to overwrite an earlier run.
cp "$root/$kind/input.inp" "$root/$kind/case.json" "$run/"
cd "$run"
module load mcnp6
export OMP_NUM_THREADS=1
exe=${MCNP_EXE:-mcnp6.mpi}
command -v "$exe" > executable.txt
date -u > started_utc.txt
srun --ntasks="${SLURM_NTASKS:-112}" "$exe" i=input.inp o=outp runtpe=runtpe tasks 1 > stdout.txt 2> stderr.txt
date -u > finished_utc.txt
