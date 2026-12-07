#!/bin/bash
#SBATCH --job-name=fns-keff
#SBATCH --nodes=1
#SBATCH --ntasks=112
#SBATCH --cpus-per-task=1
#SBATCH --time=08:00:00
#SBATCH --mem=64G
#SBATCH --array=0-17%1
#SBATCH --output=slurm-%A_%a.out
set -euo pipefail
# Submit from this directory: sbatch run.sbatch run_001
# Add any required module loads here. Pass --account/--partition to sbatch.
export OMP_NUM_THREADS=1
STUDY="${SLURM_SUBMIT_DIR:-$PWD}"
CLUSTER="$(cd "$STUDY/../.." && pwd)"
ATTEMPT="${1:-run_001}"
[[ "$ATTEMPT" =~ ^[A-Za-z0-9][A-Za-z0-9_.-]*$ ]] || { echo 'Invalid run label'; exit 2; }
CASES=()
for mesh in coarse medium fine; do
    for groups in 030 070 250; do
        for sn in 08 16; do CASES+=("${mesh}_g${groups}_s${sn}"); done
    done
done
INDEX="${SLURM_ARRAY_TASK_ID:?Submit as a Slurm array}"
[[ "$INDEX" =~ ^[0-9]+$ ]] && (( INDEX < 18 )) || { echo 'Invalid array index'; exit 2; }
CASE="$STUDY/cases/${CASES[$INDEX]}"
[[ -f "$CASE/input.inp" ]] || { echo "Missing input: $CASE/input.inp"; exit 2; }
[[ -x "$CLUSTER/partisn_ln" ]] || { echo "Missing executable: $CLUSTER/partisn_ln"; exit 2; }
[[ -r /usr/projects/data/nuclear/ndi/special/endf8_ss/gendir.ss ]] || { echo 'Cannot read GENDIR'; exit 2; }
mkdir -p "$CASE/raw"
RUN="$CASE/raw/$ATTEMPT"
# Exclusive creation protects earlier runs. Use a new label to rerun cases.
mkdir "$RUN" || { echo "Run already exists: $RUN"; exit 2; }
cp "$CASE/input.inp" "$RUN/input.inp"
ln -s "$CLUSTER/partisn_ln" "$RUN/partisn_ln"
cd "$RUN"
SECONDS=0
finish() {
    code=$?
    trap - EXIT
    printf '%s\n' "$SECONDS" > wall_seconds.txt
    printf '%s\n' "$code" > exit_code.txt
    exit "$code"
}
trap finish EXIT
srun --ntasks="${SLURM_NTASKS:-112}" ./partisn_ln input.inp > stdout.txt 2> stderr.txt
