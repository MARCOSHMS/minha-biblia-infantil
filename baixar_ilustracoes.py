import json
import os
import sys
import time
from io import BytesIO
from google import genai
from google.genai import types
from PIL import Image

ARQUIVO_JSON = "historias.json"
PASTA_SAIDA = "assets"
IMAGENS_POR_HISTORIA = 5
MODELO_IMAGEM = os.getenv("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")

ESTILO_INFANTIL = (
    "Ilustração infantil acolhedora estilo livro ilustrado moderno, "
    "traços suaves e limpos, cores equilibradas, sem texto, letras, balões ou marcas d'água. Cena: "
)


def validar_historias(historias):
    erros = []
    todos_arquivos = []

    for h in historias:
        hid = h.get("id", "sem-id")
        imgs = [s for s in h.get("secoes", []) if s.get("tipo") == "imagem"]
        if len(imgs) != IMAGENS_POR_HISTORIA:
            erros.append(f"{hid}: possui {len(imgs)} imagens (esperado {IMAGENS_POR_HISTORIA})")
        for img in imgs:
            nome = (img.get("arquivo") or "").strip()
            if not nome:
                erros.append(f"{hid}: imagem sem campo 'arquivo'")
            elif not nome.lower().endswith((".jpg", ".jpeg")):
                erros.append(f"{hid}: arquivo '{nome}' deve terminar em .jpg")
            else:
                todos_arquivos.append(nome)

    vistos = set()
    duplicados = set()
    for nome in todos_arquivos:
        if nome in vistos:
            duplicados.add(nome)
        vistos.add(nome)
    for dup in sorted(duplicados):
        erros.append(f"Arquivo duplicado: {dup}")

    return erros


def executar():
    if not os.path.exists(ARQUIVO_JSON):
        print(f"[ERRO] {ARQUIVO_JSON} não encontrado.")
        sys.exit(1)

    with open(ARQUIVO_JSON, "r", encoding="utf-8") as f:
        historias = json.load(f)

    erros = validar_historias(historias)
    if erros:
        print("Validação falhou:")
        for e in erros:
            print(" -", e)
        sys.exit(1)

    os.makedirs(PASTA_SAIDA, exist_ok=True)
    client = genai.Client()

    geradas = 0
    falhas = 0

    for h in historias:
        for s in h["secoes"]:
            if s.get("tipo") != "imagem":
                continue

            nome = s["arquivo"].strip()
            destino = os.path.join(PASTA_SAIDA, nome)

            if os.path.exists(destino):
                print(f"[OK] Já existe: {nome}")
                continue

            print(f"[GERANDO] {nome} ({MODELO_IMAGEM})...")
            try:
                resp = client.models.generate_content(
                    model=MODELO_IMAGEM,
                    contents=ESTILO_INFANTIL + s["prompt"],
                    config=types.GenerateContentConfig(
                        response_modalities=["IMAGE"],
                        image_config=types.ImageConfig(aspect_ratio="16:9"),
                    ),
                )

                salvou = False
                if resp.candidates and resp.candidates[0].content and resp.candidates[0].content.parts:
                    for part in resp.candidates[0].content.parts:
                        if part.inline_data:
                            imagem = Image.open(BytesIO(part.inline_data.data)).convert("RGB")
                            imagem.save(destino, format="JPEG", quality=85, optimize=True)
                            salvou = True
                            break

                if salvou:
                    geradas += 1
                    print(f"[SALVO] {destino}")
                else:
                    falhas += 1
                    print(f"[AVISO] Sem imagem retornada para {nome}")

                time.sleep(2)
            except Exception as err:
                falhas += 1
                print(f"[ERRO] {nome}: {err}")

    print(f"\nResumo: {geradas} geradas | {falhas} falhas.")


if __name__ == "__main__":
    executar()
