import os
from ollama import Client

client = Client(host="http://127.0.0.1:11434")

# Caminhos das imagens
img_bom = "output/images/KEEP/ltr-1_family-3_s_1.fa.c2g_page_000.png"
img_ruim = "output/images/REMOVE/rnd-1_family-17.fa.c2g_page_000.png"
img_unknown = "output/images/REMOVE/rnd-1_family-2.fa.c2g_page_000.png"

# Validação básica para garantir que todos os arquivos existem antes de chamar a API
for path in [img_bom, img_ruim, img_unknown]:
    if not os.path.exists(path):
        raise FileNotFoundError(f"Arquivo de imagem não encontrado: {path}")

messages = [
    {
        "role": "system",
        "content": (
            "Você é um especialista em controle de qualidade de bioinformática para Elementos Transponíveis (TEs). "
            "Sua tarefa é analisar relatórios visuais (dotplots, cobertura, domínios proteicos) e classificar amostras."
        )
    },
    {
        "role": "user",
        "content": (
            "Aqui está um EXEMPLO BOM de referência (Imagem 1):\n"
            "- Característica: Dotplot com diagonal limpa, cobertura contínua e proteínas bem mapeadas (gag, pol, env)."
        ),
        "images": [img_bom]
    },
    {
        "role": "user",
        "content": (
            "Aqui está um EXEMPLO RUIM de referência (Imagem 2):\n"
            "- Característica: Consenso muito longo (>20kb), fragmentação excessiva, dotplot ruidoso."
        ),
        "images": [img_ruim]
    },
    {
        "role": "user",
        "content": (
            "Agora, classifique esta TERCEIRA IMAGEM (Amostra Desconhecida) como 'KEEP' (BOM) ou 'REMOVE' (RUIM).\n"
            "Justifique sua resposta detalhando o Dotplot e o mapeamento de proteínas observado."
        ),
        "images": [img_unknown]
    }
]

print("Analisando imagem com o gemma3:12b...\n")

response = client.chat(
    model="gemma3:12b",
    messages=messages,
    stream=True
)

full_text = ""
for chunk in response:
    # Acesso via atributo em vez de dicionário
    if chunk.message and chunk.message.content:
        content = chunk.message.content
        full_text += content
        print(content, end="", flush=True)  # Exibe em tempo real

print("\n\n--- Análise Concluída ---")
