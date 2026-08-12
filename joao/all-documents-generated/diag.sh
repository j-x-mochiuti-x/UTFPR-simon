#!/bin/bash
#SBATCH --job-name=diag-ssh
#SBATCH --output=diag-ssh-%j.out
#SBATCH --error=diag-ssh-%j.err
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:03:00

echo "===== Hostname ====="
hostname

echo "===== Testando SSH sem senha para ccctcp ====="
ssh -o BatchMode=yes -o ConnectTimeout=5 ccctcp echo "SSH OK, conectado em \$(hostname)"
echo "Código de saída do SSH: $?"

echo "===== Tentando abrir o túnel ====="
ssh -f -N -o BatchMode=yes -o ConnectTimeout=5 -L 11434:localhost:11434 ccctcp
echo "Código de saída ao abrir túnel: $?"

sleep 2

echo "===== Testando se a porta 11434 respondeu via túnel ====="
curl -s http://localhost:11434/api/tags
echo ""
echo "Código de saída do curl: $?"

echo "===== Processos ssh ainda rodando ====="
ps aux | grep ssh | grep -v grep
