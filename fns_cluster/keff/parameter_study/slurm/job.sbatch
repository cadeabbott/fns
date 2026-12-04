#!/bin/bash
#SBATCH --job-name=fns-keff
#SBATCH --nodes=1
#SBATCH --ntasks=112
#SBATCH --cpus-per-task=1
#SBATCH --time=08:00:00
#SBATCH --mem=64G
set -euo pipefail
# submit.py passes absolute paths; no dependency on the caller's directory.
STUDY_DIR="$1"
RESOURCES="$2"
ATTEMPT="$3"
PYTHON_BIN="$4"
shift 4
if [[ -f "$STUDY_DIR/slurm/site_env.sh" ]]; then
    source "$STUDY_DIR/slurm/site_env.sh"
fi
exec "$PYTHON_BIN" "$STUDY_DIR/scripts/run_case.py" \
    --study "$STUDY_DIR" --resources "$RESOURCES" \
    --index "${SLURM_ARRAY_TASK_ID:?Submit using scripts/submit.py}" --attempt "$ATTEMPT"
