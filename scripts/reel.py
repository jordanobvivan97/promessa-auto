"""Renderiza um post do tipo "reel" (post.json) em vídeo vertical 1080x1920 com texto animado.

Chamado pelo render.py quando "tipo" é "reel". Cada slide do post é uma "tela" (layout "frase"):
os blocos de texto separados por linha em branco entram um de cada vez, com fade e leve subida.

Gera na pasta do post:
- reel.mp4   (H.264 + AAC, 30 fps; silencioso, ou com a faixa de marca.json "reel_audio" se existir)
- capa.jpg   (capa do Reel: primeira tela completa)
- tela-NN.jpg (estado final de cada tela, para conferência visual)
"""
import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

import render as R

W, H = 1080, 1920
FPS = 30
# Área segura do Reels: o topo tem o nome do perfil e o rodapé tem legenda/botões; a direita tem os ícones.
TOPO, BASE = 250, 1500
LARG_TEXTO = 800  # centralizado: de 140 a 940, longe dos ícones da direita

FADE = 0.45       # entrada de cada bloco
SUBIDA = 26       # pixels que o bloco sobe enquanto aparece
TROCA = 0.35      # fade de saída entre telas
FIM_EXTRA = 1.0   # segura a última tela um pouco mais


def tempo_leitura(texto):
    palavras = len(texto.split())
    return max(1.1, 0.45 + 0.25 * palavras)


def fundo_tela(t, s, marca, vapor=1.0):
    img = Image.new("RGB", (W, H), t["fundo"])
    d = ImageDraw.Draw(img)
    if s.get("etiqueta"):
        f = R.fonte("sans_b", 26)
        txt = " ".join(s["etiqueta"].upper())
        d.text(((W - d.textlength(txt, font=f)) / 2, TOPO + 20), txt, font=f, fill=t["acento"])
    R.xicara(d, W // 2, BASE - 130, 1.0, t["acento"])
    f = R.fonte("sans", 26)
    d.text(((W - d.textlength(marca, font=f)) / 2, BASE - 50), marca, font=f, fill=t["suave"])
    return img


def blocos_da_tela(s):
    return [b.strip("\n") for b in s["texto"].split("\n\n") if b.strip()]


def layout_tela(t, s):
    """Escolhe o tamanho de fonte e devolve as camadas RGBA de cada bloco com a posição final."""
    blocos = blocos_da_tela(s)
    medida = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    topo = TOPO + (110 if s.get("etiqueta") else 40)
    area = (BASE - 260) - topo
    entre, espaco_bloco = 1.3, 0.75
    escolha = None
    for tam in range(84, 46, -2):
        f = R.fonte("serif_it", tam, "Medium")
        linhas = [R.quebrar(medida, b, f, LARG_TEXTO) for b in blocos]
        alt = sum(len(l) * tam * entre for l in linhas) + (len(blocos) - 1) * tam * espaco_bloco
        if alt > area:
            continue
        # prefere o maior tamanho em que nenhuma linha escrita precisa ser quebrada de novo
        sem_quebra = all(len(l) == len(b.split("\n")) for l, b in zip(linhas, blocos))
        if escolha is None:
            escolha = (tam, f, linhas, alt)
        if sem_quebra:
            escolha = (tam, f, linhas, alt)
            break
    if escolha is None:
        raise ValueError(f"Tela do reel não cabe: {s['texto'][:60]}...")
    tam, f, linhas, alt = escolha
    y = topo + (area - alt) / 2
    camadas = []
    for ls in linhas:
        h = int(len(ls) * tam * entre) + 20
        cam = Image.new("RGBA", (W, h), (0, 0, 0, 0))
        dc = ImageDraw.Draw(cam)
        for i, linha in enumerate(ls):
            x = (W - dc.textlength(linha, font=f)) / 2
            dc.text((x, i * tam * entre), linha, font=f, fill=t["texto"])
        camadas.append((cam, int(y)))
        y += len(ls) * tam * entre + tam * espaco_bloco
    return camadas


def com_alpha(cam, a):
    if a >= 1:
        return cam
    c = cam.copy()
    c.putalpha(c.getchannel("A").point(lambda v: int(v * a)))
    return c


def compor(base, camadas, alphas):
    img = base.convert("RGBA")
    for (cam, y), a in zip(camadas, alphas):
        if a <= 0:
            continue
        dy = int(SUBIDA * (1 - a))
        img.alpha_composite(com_alpha(cam, a), (0, y + dy))
    return img.convert("RGB")


def suave(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def roteiro(post):
    """Lista de (tela, base, camadas, tempos de entrada, duração da tela)."""
    t = R.TEMAS[post.get("tema", "papel")]
    marca = json.loads((R.RAIZ / "marca.json").read_text(encoding="utf-8"))["assinatura_rodape"]
    telas = []
    n = len(post["slides"])
    for i, s in enumerate(post["slides"]):
        base = fundo_tela(t, s, marca)
        camadas = layout_tela(t, s)
        blocos = blocos_da_tela(s)
        # a primeira tela já começa com o gancho visível (é o que segura nos primeiros segundos)
        entradas, tempo = [], (-FADE if i == 0 else 0.25)
        for b in blocos:
            entradas.append(tempo)
            tempo += FADE + tempo_leitura(b)
        dur = tempo + (FIM_EXTRA if i == n - 1 else 0) + TROCA
        telas.append((base, camadas, entradas, dur, t))
    return telas


def frames(telas):
    fundo = None
    for k, (base, camadas, entradas, dur, t) in enumerate(telas):
        fundo = Image.new("RGB", (W, H), t["fundo"])
        total = int(round(dur * FPS))
        ultima = k == len(telas) - 1
        for fr in range(total):
            s = fr / FPS
            alphas = [suave((s - e) / FADE) for e in entradas]
            img = compor(base, camadas, alphas)
            saida = (dur - s) / TROCA
            if not ultima and saida < 1:
                img = Image.blend(fundo, img, suave(saida))
            yield img


def renderizar_reel(pasta):
    pasta = Path(pasta)
    post = json.loads((pasta / "post.json").read_text(encoding="utf-8"))
    for velho in list(pasta.glob("tela-*.jpg")) + list(pasta.glob("slide-*.jpg")) + [pasta / "capa.jpg", pasta / "reel.mp4"]:
        if velho.exists():
            velho.unlink()
    telas = roteiro(post)
    saida = []
    for i, (base, camadas, entradas, dur, t) in enumerate(telas, 1):
        img = compor(base, camadas, [1] * len(camadas))
        img.save(pasta / f"tela-{i:02d}.jpg", "JPEG", quality=90)
        saida.append(f"tela-{i:02d}.jpg")
        if i == 1:
            img.save(pasta / "capa.jpg", "JPEG", quality=90)
    duracao = sum(x[3] for x in telas)

    marca = json.loads((R.RAIZ / "marca.json").read_text(encoding="utf-8"))
    audio = marca.get("reel_audio")
    audio = (R.RAIZ / audio) if audio else None
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if audio and audio.exists():
        cmd += ["-stream_loop", "-1", "-i", str(audio),
                "-af", f"afade=t=out:st={max(0, duracao - 1.5):.2f}:d=1.5,volume=0.6"]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
    cmd += ["-map", "0:v", "-map", "1:a", "-shortest",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-profile:v", "high", "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
            "-movflags", "+faststart", str(pasta / "reel.mp4")]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for img in frames(telas):
        proc.stdin.write(img.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg falhou ao gerar o reel")
    saida += ["capa.jpg", f"reel.mp4 ({duracao:.1f}s)"]
    if not (10 <= duracao <= 40):
        saida.append(f"AVISO: duração {duracao:.1f}s fora da faixa 10 a 40s")
    return saida
