#!/bin/bash
#SBATCH --job-name=fns-mcnp
#SBATCH --nodes=1
#SBATCH --ntasks=112
#SBATCH --cpus-per-task=1
#SBATCH --time=08:00:00
#SBATCH --mem=64G
#SBATCH --array=0-2
#SBATCH --output=slurm-mcnp-%A_%a.out

# Submit from selected_model/: sbatch run_mcnp.sbatch run_001
# The MCNP module supplies the site executable and nuclear-data environment.
set -euo pipefail
module load mcnp6
export OMP_NUM_THREADS=1
MCNP_EXE="${MCNP_EXE:-mcnp6.mpi}"

models=(M0 M1 M2)
model="${models[$SLURM_ARRAY_TASK_ID]}"
model_directory="$SLURM_SUBMIT_DIR/$model"
run_label="${1:-run_001}"
run_directory="$model_directory/raw/$run_label"

# Use an MPI-enabled executable found on PATH, or set MCNP_EXE to its full path.
command -v "$MCNP_EXE" >/dev/null

# Refuse to overwrite an earlier run.
mkdir -p "$model_directory/raw"
mkdir "$run_directory"
cp "$model_directory/input.inp" "$run_directory/input.inp"
cd "$run_directory"

# 112 total MPI ranks, one OpenMP thread per rank.
# Runtime is reported by MCNP; no wall-time timer is added here.
set +e
srun --ntasks=112 "$MCNP_EXE" i=input.inp o=outp runtpe=runtpe tasks 1 \
    > stdout.txt 2> stderr.txt
exit_code=$?
printf '%s\n' "$exit_code" > exit_code.txt
exit "$exit_code"
