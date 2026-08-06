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
unset OLLAMA_HOST
unset OLLAMA_MODELS
export PATH=$HOME/ollama-local/bin:$PATH

which ollama || { echo "ERRO: ollama não encontrado no PATH"; exit 1; }
export OLLAMA_NUM_THREAD=16
export OMP_NUM_THREADS=16

cat /sys/fs/cgroup/cpu.max 2>/dev/null
nproc

# Inicia Ollama em background
ollama serve &
OLLAMA_PID=$!

# Aguarda Ollama subir
UP=0
for i in {1..30}; do
    python3 -c "import urllib.request; urllib.request.urlopen('http://localhost:11434/api/tags', timeout=2)" 2>/dev/null && { UP=1; break; }
    sleep 1
done
if [ "$UP" -eq 0 ]; then
    echo "ERRO: Ollama não subiu a tempo"
    kill $OLLAMA_PID 2>/dev/null
    exit 1
fi

echo "Ollama OK, verificando modelos..."
ollama list

echo "=== TESTE MANUAL DE VISION ==="
IMG_PATH="output/images/KEEP/ltr-1_family-3_s_1.fa.c2g_page_000.png"

if [ ! -f "$IMG_PATH" ]; then
    echo "ERRO: Arquivo de imagem não encontrado em $IMG_PATH"
else
    IMG_B64=$(base64 -w 0 "$IMG_PATH")
    curl -s -H "Content-Type: application/json" \
      -d '{
        "model": "qwen2.5vl:7b",
        "prompt": "Describe this image.",
        "images": ["'"$IMG_B64"'"],
        "stream": false
      }' \
      http://localhost:11434/api/generate || echo "ERRO: Falha na chamada ao Ollama"
fi

echo "=== FIM DO TESTE ==="
echo "Iniciando pipeline..."
python3 main.py --config config.yaml --debug

# Finaliza Ollama
kill $OLLAMA_PID

