#!/bin/bash
#SBATCH --job-name=fns-keff
#SBATCH --nodes=1
#SBATCH --ntasks=112
#SBATCH --cpus-per-task=1
#SBATCH --time=08:00:00
#SBATCH --exclusive
#SBATCH --mem=0
#SBATCH --array=0-17%1
#SBATCH --output=slurm-%A_%a.out

# Submit from this directory: sbatch run.sbatch run_001
# All node memory avoids the former 64 GB cap on fine/250-group cases.
# Add any required module loads here.
set -euo pipefail
export OMP_NUM_THREADS=1

study_directory="$SLURM_SUBMIT_DIR"
executable="$study_directory/../../partisn_ln"
run_label="${1:-run_001}"

# Case order: coarse/medium/fine, then 30/70/250 groups, then S8/S16.
cases=()
for mesh in coarse medium fine; do
    for groups in 030 070 250; do
        for order in 08 16; do
            cases+=("${mesh}_g${groups}_s${order}")
        done
    done
done
case_name="${cases[$SLURM_ARRAY_TASK_ID]}"
case_directory="$study_directory/cases/$case_name"
run_directory="$case_directory/raw/$run_label"

# mkdir fails if this run already exists, so earlier outputs are preserved.
mkdir -p "$case_directory/raw"
mkdir "$run_directory"
cp "$case_directory/input.inp" "$run_directory/input.inp"
cd "$run_directory"

# Save only the exit status. Runtime is read from PARTISN's own output.
set +e
srun --ntasks=112 "$executable" input.inp > stdout.txt 2> stderr.txt
exit_code=$?
printf '%s\n' "$exit_code" > exit_code.txt
exit "$exit_code"
