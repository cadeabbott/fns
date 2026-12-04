#!/bin/bash
#SBATCH --job-name=fns-collect
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:15:00
#SBATCH --mem=4G
set -euo pipefail
STUDY_DIR="$1"
ATTEMPT="$2"
PYTHON_BIN="$3"
if [[ -f "$STUDY_DIR/slurm/site_env.sh" ]]; then
    source "$STUDY_DIR/slurm/site_env.sh"
fi
exec "$PYTHON_BIN" "$STUDY_DIR/scripts/collect.py" --study "$STUDY_DIR" --attempt "$ATTEMPT"
