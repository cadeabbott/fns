#!/bin/bash
#SBATCH --job-name=fns-fine250
#SBATCH --nodes=1
#SBATCH --ntasks=112
#SBATCH --cpus-per-task=1
#SBATCH --exclusive
#SBATCH --time=08:00:00
#SBATCH --mem=0
#SBATCH --array=0-1%1
#SBATCH --output=slurm-fine250-%A_%a.out

# Submit from this directory: sbatch rerun_fine_250.sbatch measurement_001
# --mem=0 requests all available node memory instead of the original 64 GB.
# Add any required module loads here.
set -euo pipefail
export OMP_NUM_THREADS=1

study_directory="$SLURM_SUBMIT_DIR"
executable="$study_directory/../../partisn_ln"
cases=(fine_g250_s08 fine_g250_s16)
case_name="${cases[$SLURM_ARRAY_TASK_ID]}"
case_directory="$study_directory/cases/$case_name"
run_label="${1:-run_001}"
run_directory="$case_directory/raw/$run_label"

# Reuse the named run without cleaning solver files; PARTISN overwrites them.
mkdir -p "$run_directory"
# Invalidate the previous exit status until this rerun finishes successfully.
printf '1\n' > "$run_directory/exit_code.txt"
cp "$case_directory/input.inp" "$run_directory/input.inp"
cd "$run_directory"

set +e
srun --ntasks=112 "$executable" input.inp > stdout.txt 2> stderr.txt
exit_code=$?
printf '%s\n' "$exit_code" > exit_code.txt
exit "$exit_code"
