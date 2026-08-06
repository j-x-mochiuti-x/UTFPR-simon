import os
import base64
import requests

image_path = "output/TE2976_SO2_FAM116_page_000.png"

if not os.path.exists(image_path):
    raise FileNotFoundError(f"Imagem não encontrada: {image_path}")

# Codifica a imagem em base64 (obrigatório para /api/generate)
with open(image_path, "rb") as f:
    img_b64 = base64.b64encode(f.read()).decode("utf-8")

r = requests.post("http://127.0.0.1:11434/api/generate", json={
    "model": "qwen2.5vl:7b",
    "prompt": "In panel C, is there more than one diagonal line? Answer only yes or no.",
    "images": [img_b64],
    "stream": False,
    "options": {"num_ctx": 8192, "num_predict": 64, "temperature": 0.0}
})
print(r.json().get("response", "(vazio)"))
