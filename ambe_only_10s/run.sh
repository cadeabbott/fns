#!/bin/bash
#SBATCH --job-name=r3-ambe-10s
#SBATCH --nodes=1
#SBATCH --ntasks=112
#SBATCH --cpus-per-task=1
#SBATCH --time=08:00:00

set -e
cd "$SLURM_SUBMIT_DIR"
module load mcnp6
export OMP_NUM_THREADS=1

srun --ntasks=112 mcnp6.mpi i=input.inp o=outp runtpe=runtpe ptrac=ptrac.h5 tasks 1
