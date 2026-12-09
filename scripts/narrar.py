"""Narra os reels com a voz da marca (ElevenLabs) e remonta o vídeo no tempo da fala.

Roda no GitHub Actions (workflow narrar.yml), porque precisa da chave ELEVENLABS_API_KEY.
Cada bloco de texto da tela vira um áudio em <pasta>/voz/; o reel.mp4 é refeito com a fala
e grava-se <pasta>/narrado.json. Se o texto ou a voz não mudaram, não narra de novo.

Uso: python scripts/narrar.py [pasta ...]
Sem argumentos: reels da fila de hoje em diante (fuso de São Paulo) e os de teste/.
Sai com código 1 se algum reel não pôde ser narrado (o GitHub avisa por e-mail).
"""
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reel  # noqa: E402
from validar import EMOJI  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
TZ = ZoneInfo("America/Sao_Paulo")
URL = "https://api.elevenlabs.io/v1/text-to-speech/{voz}?output_format=mp3_44100_128"


def textos(post):
    """Texto falado de cada bloco, na ordem das telas (a etiqueta não é narrada)."""
    out = []
    for s in post["slides"]:
        for b in reel.blocos_da_tela(s):
            out.append(" ".join(EMOJI.sub("", b).replace('"', "").split()))
    return out


def assinatura(post, cfg):
    base = json.dumps([cfg.get("voice_id"), cfg.get("model_id"), cfg.get("voice_settings"), textos(post)],
                      ensure_ascii=False)
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:16]


def falar(texto, anterior, seguinte, cfg, chave, destino):
    corpo = {"text": texto, "model_id": cfg.get("model_id", "eleven_multilingual_v2"),
             "voice_settings": cfg.get("voice_settings", {})}
    if anterior:
        corpo["previous_text"] = anterior
    if seguinte:
        corpo["next_text"] = seguinte
    for tentativa in range(3):
        r = requests.post(URL.format(voz=cfg["voice_id"]), json=corpo, timeout=120,
                          headers={"xi-api-key": chave, "accept": "audio/mpeg"})
        if r.status_code == 200 and r.content:
            destino.write_bytes(r.content)
            return
        if r.status_code in (401, 402, 403, 404, 422):  # chave, crédito, voz ou texto: não adianta repetir
            break
    raise RuntimeError(f"ElevenLabs {r.status_code}: {r.text[:300]}")


def narrar(pasta, cfg, chave):
    post = json.loads((pasta / "post.json").read_text(encoding="utf-8"))
    marca_arq = pasta / "narrado.json"
    ass = assinatura(post, cfg)
    if marca_arq.exists() and json.loads(marca_arq.read_text(encoding="utf-8")).get("assinatura") == ass:
        print(f"[ok] {pasta.relative_to(RAIZ)} já narrado")
        return
    voz = pasta / "voz"
    if voz.exists():
        shutil.rmtree(voz)
    voz.mkdir()
    ts = textos(post)
    arquivos = []
    for i, t in enumerate(ts):
        arq = voz / f"bloco-{i + 1:02d}.mp3"
        falar(t, " ".join(ts[:i])[-300:], " ".join(ts[i + 1:])[:300], cfg, chave, arq)
        arquivos.append(arq)
    saida = reel.renderizar_reel(pasta, vozes=arquivos)
    marca_arq.write_text(json.dumps({"assinatura": ass, "voice_id": cfg["voice_id"],
                                     "narrado_em": datetime.now(TZ).isoformat(timespec="minutes"),
                                     "render": saida}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[narrado] {pasta.relative_to(RAIZ)} {saida[-1]}")


def alvos_padrao():
    hoje = datetime.now(TZ).date().isoformat()
    out = []
    for pj in sorted(list((RAIZ / "fila").glob("*/*/post.json")) + list((RAIZ / "teste").glob("*/post.json"))):
        dia = pj.parent.parent.name
        if pj.parent.parent.parent.name == "fila" and dia < hoje:
            continue
        if json.loads(pj.read_text(encoding="utf-8")).get("tipo") == "reel":
            out.append(pj.parent)
    return out


def main(args):
    marca = json.loads((RAIZ / "marca.json").read_text(encoding="utf-8"))
    cfg = marca.get("reel_voz") or {}
    if not cfg.get("ativo"):
        print("Narração desligada em marca.json (reel_voz.ativo = false).")
        return
    chave = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    alvos = [Path(a).resolve() for a in args] if args else alvos_padrao()
    if not alvos:
        print("Nenhum reel para narrar.")
        return
    if not chave:
        print("ERRO: falta o segredo ELEVENLABS_API_KEY no repositório.", file=sys.stderr)
        sys.exit(1)
    falhas = 0
    for pasta in alvos:
        try:
            narrar(pasta, cfg, chave)
        except Exception as e:  # noqa: BLE001
            falhas += 1
            print(f"ERRO ao narrar {pasta}: {e}", file=sys.stderr)
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
