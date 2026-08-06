#!/bin/bash

#SBATCH --job-name=main-ollama
#SBATCH --output=main-%j.out
#SBATCH --error=main-%j.err
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=16
#SBATCH --mail-type=ALL
#SBATCH --mail-user=jmochiuti@alunos.utfpr.edu.br

module load prog_lang/python3.14

# Define a pasta de modelos no seu usuário
export OLLAMA_MODELS=/home/joaomochiuti/.ollama/models

# Aumenta o contexto para 8192 tokens
export OLLAMA_CONTEXT_LENGTH=16384

# 1. Inicia o servidor Ollama usando o caminho EXATO que encontramos
/home/joaomochiuti/ollama-local/bin/ollama serve &
OLLAMA_PID=$!

# Aguarda 10 segundos para o servidor inicializar no nó de computação
sleep 10

# 2. Garante que o modelo estará disponível
/home/joaomochiuti/ollama-local/bin/ollama pull qwen2.5vl:7b

# 3. Executa o seu script Python
python3 ollama_vision_comparacao.py


kill $OLLAMA_PID
