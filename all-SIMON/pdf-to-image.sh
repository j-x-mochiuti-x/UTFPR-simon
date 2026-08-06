#!/bin/bash
#SBATCH --job-name=pdf-to-image
#SBATCH --output=pdf-to-image-%j.out
#SBATCH --error=pdf-to-image-%j.err
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=8
#SBATCH --mail-type=ALL
#SBATCH --mail-user=jmochiuti@alunos.utfpr.edu.br

module load prog_lang/python3.14
python3 pdf-to-image.py 
