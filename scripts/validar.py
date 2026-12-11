"""Valida posts da fila antes de renderizar/publicar. Sai com código 1 se houver erro.

Uso: python scripts/validar.py fila/2026-11-08
"""
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PROIBIDOS = ["—", "–"]  # travessões: regra da marca
JARGAO = ["gatilho mental", "high value", "energia masculina", "vibrar alto", "mulher de valor", "narcisista"]
SENSIVEIS = ["violência", "agress", "abuso", "bate", "ameaça", "suicíd", "medo constante"]
LAYOUTS = {"capa", "texto", "lista", "frase", "fechamento", "relato"}
RELATO_DESDE = "2026-12-12"  # a partir deste lote, todo dia leva pelo menos 1 post no formato relato
FALSO_REAL = ["história real", "historia real", "relato real", "aconteceu de verdade", "caso real", "relato de seguidora",
              "mensagem de seguidora", "uma seguidora me"]


def eh_relato(p):
    return bool(p.get("slides")) and all(s.get("layout") == "relato" for s in p["slides"])


def pautas_recentes(dias=30, excluir=None):
    limite = date.today() - timedelta(days=dias)
    usadas = {}
    for base in ("fila", "publicados"):
        for pj in (RAIZ / base).glob("*/*/post.json"):
            if excluir and pj.parent.resolve() == Path(excluir).resolve():
                continue
            try:
                d = date.fromisoformat(pj.parent.parent.name)
            except ValueError:
                continue
            if d >= limite:
                p = json.loads(pj.read_text(encoding="utf-8"))
                usadas.setdefault(p.get("pauta_id"), []).append(str(pj.parent.relative_to(RAIZ)))
    return usadas


EMOJI = re.compile("[\U0001F000-\U0001FFFF\u2600-\u27BF\uFE0F\u200D]")


def norm_cta(t):
    t = EMOJI.sub("", t).lower().replace("nesse post", "nesse vídeo")
    return " ".join(t.split()).strip()


def cta_anterior(pasta, p):
    """Índice de CTA do post imediatamente anterior (por dia e horário) na fila ou nos publicados."""
    chave = (Path(pasta).resolve().parent.name, p["horario"])
    melhor = None
    for base in ("fila", "publicados"):
        for pj in (RAIZ / base).glob("*/*/post.json"):
            if pj.parent.resolve() == Path(pasta).resolve():
                continue
            q = json.loads(pj.read_text(encoding="utf-8"))
            if not isinstance(q.get("cta"), int):
                continue
            k = (pj.parent.parent.name, q.get("horario", ""))
            if k < chave and (melhor is None or k > melhor[0]):
                melhor = (k, q["cta"])
    return melhor[1] if melhor else None


def todos_textos(p):
    out = [p.get("legenda", "")]
    for s in p["slides"]:
        for k in ("titulo", "subtitulo", "texto", "etiqueta", "assinatura"):
            if s.get(k):
                out.append(s[k])
        out += s.get("itens", [])
    return out


def validar_post(pasta):
    erros, avisos = [], []
    p = json.loads((pasta / "post.json").read_text(encoding="utf-8"))
    for campo in ("id", "pauta_id", "tipo", "horario", "slides", "legenda", "ebook"):
        if campo not in p:
            erros.append(f"falta o campo '{campo}'")
    if erros:
        return erros, avisos
    n = len(p["slides"])
    if p["tipo"] == "estatico" and n != 1:
        erros.append("estático precisa de exatamente 1 slide")
    if p["tipo"] == "carrossel" and not (3 <= n <= 10):
        erros.append("carrossel precisa de 3 a 10 slides (limite da API: 10)")
    if p["tipo"] == "reel":
        if not (2 <= n <= 6):
            erros.append("reel precisa de 2 a 6 telas")
        if any(s.get("layout") != "frase" or not s.get("texto") for s in p["slides"]):
            erros.append("no reel, toda tela usa layout 'frase' com 'texto'")
        palavras = sum(len(s.get("texto", "").split()) for s in p["slides"])
        if palavras > 70:
            erros.append(f"reel com {palavras} palavras na tela (máximo 70)")
    if p["tipo"] not in ("carrossel", "estatico", "reel"):
        erros.append(f"tipo inválido: {p['tipo']}")
    if not re.fullmatch(r"\d{2}:\d{2}", p["horario"]):
        erros.append("horario deve ser HH:MM")
    for s in p["slides"]:
        if s.get("layout") not in LAYOUTS:
            erros.append(f"layout inválido: {s.get('layout')}")
    textos = todos_textos(p)
    junto = "\n".join(textos)
    for ch in PROIBIDOS:
        if ch in junto:
            erros.append("contém travessão (proibido pela marca)")
    for j in JARGAO:
        if j in junto.lower():
            erros.append(f"jargão de coach/psicologia pop: '{j}'")
    if len(p["legenda"]) > 2200:
        erros.append("legenda acima de 2200 caracteres")
    tags = re.findall(r"#\w+", p["legenda"])
    if len(tags) > 5:
        erros.append("mais de 5 hashtags")
    if any(w in junto.lower() for w in SENSIVEIS) and not ("180" in p["legenda"] or "188" in p["legenda"]):
        erros.append("tema sensível sem indicação de ajuda (Ligue 180 / CVV 188) na legenda")
    marca = json.loads((RAIZ / "marca.json").read_text(encoding="utf-8"))
    ctas = marca.get("ctas") or []
    if ctas:
        i = p.get("cta")
        if not isinstance(i, int) or not 0 <= i < len(ctas):
            erros.append(f"falta o campo 'cta' (índice de 0 a {len(ctas) - 1} da lista 'ctas' em marca.json)")
        else:
            alvo = norm_cta(ctas[i])
            if alvo not in norm_cta(p["legenda"]):
                erros.append(f"legenda sem o CTA {i}: '{ctas[i]}'")
            if p["tipo"] in ("carrossel", "reel"):
                ult = p["slides"][-1]
                if alvo not in norm_cta(ult.get("titulo", "") + " " + ult.get("texto", "")):
                    erros.append(f"último slide/tela sem o CTA {i}: '{ctas[i]}'")
            ant = cta_anterior(pasta, p)
            if ant is not None and not p.get("repost_de") and i != (ant + 1) % len(ctas):
                erros.append(f"CTA {i} fora do rodízio: o post anterior usou o {ant}, este tem que usar o "
                             f"{(ant + 1) % len(ctas)}")
    if EMOJI.search("\n".join(todos_textos(p)[1:])):
        erros.append("emoji no texto dos slides (a fonte não tem o desenho; emoji só na legenda)")
    if "link na bio" in junto.lower() or "link da bio" in junto.lower():
        if not marca.get("link_bio_ativo"):
            erros.append("CTA de link na bio, mas a página de vendas ainda não está ativa")
    usadas = pautas_recentes(excluir=pasta)
    if p["pauta_id"] in usadas and not p.get("repost_de"):
        erros.append(f"pauta repetida nos últimos 30 dias: {usadas[p['pauta_id']]}")
    lays = {s.get("layout") for s in p["slides"]}
    if "relato" in lays:
        if not eh_relato(p):
            erros.append("formato relato: todos os slides usam o layout 'relato' (sem misturar com capa, texto etc.)")
        if p["tipo"] not in ("carrossel", "estatico"):
            erros.append("formato relato só vale para carrossel ou estático")
        if p.get("tema") != "branco":
            erros.append("formato relato usa o tema 'branco'")
        if p["tipo"] == "carrossel" and not (3 <= n <= 6):
            erros.append("relato em carrossel: 3 a 6 slides")
        if any(not s.get("texto") for s in p["slides"]):
            erros.append("no relato, todo slide tem 'texto'")
        if any(f in junto.lower() for f in FALSO_REAL):
            erros.append("relato é história ilustrativa: não apresentar como real nem como relato de seguidora")
    elif p.get("tema") == "branco":
        erros.append("o tema 'branco' é exclusivo do formato relato")
    if p["tipo"] == "carrossel" and p["slides"][0]["layout"] not in ("capa", "relato"):
        avisos.append("carrossel sem capa no primeiro slide")
    return erros, avisos


def checar_mistura(pasta_dia):
    """No lote do dia, a quantidade de cada formato tem que bater com metricas/mistura.json."""
    import comparar
    dia = Path(pasta_dia).name
    try:
        date.fromisoformat(dia)
    except ValueError:
        return []
    if dia < comparar.VALE_A_PARTIR_DE:
        return []
    esperado = comparar.mistura_do_dia(dia)
    tem = {f: 0 for f in esperado}
    for pj in Path(pasta_dia).glob("*/post.json"):
        q = json.loads(pj.read_text(encoding="utf-8"))
        if q.get("repost_de") or q.get("teste"):
            continue
        tem[q["tipo"]] = tem.get(q["tipo"], 0) + 1
    erros = []
    if dia >= RELATO_DESDE:
        relatos = [pj for pj in Path(pasta_dia).glob("*/post.json")
                   if eh_relato(json.loads(pj.read_text(encoding="utf-8")))]
        if not relatos:
            erros.append("o lote precisa de pelo menos 1 post no formato relato (layout 'relato', tema 'branco')")
    if tem != esperado:
        return erros + [f"mistura do dia errada: tem {tem}, o esperado para {dia} é {esperado} "
                f"(python scripts/comparar.py --mistura {dia})"]
    return erros


def main(alvos):
    falhou = False
    pastas = []
    for a in alvos:
        a = Path(a)
        if not (a / "post.json").exists():
            for e in checar_mistura(a):
                print(f"[ERRO] {a}\n   x {e}")
                falhou = True
        pastas += [a] if (a / "post.json").exists() else sorted(x for x in a.iterdir() if (x / "post.json").exists())
    for pasta in pastas:
        erros, avisos = validar_post(pasta)
        estado = "ERRO" if erros else "ok"
        print(f"[{estado}] {pasta}")
        for e in erros:
            print("   x", e)
        for w in avisos:
            print("   !", w)
        falhou |= bool(erros)
    sys.exit(1 if falhou else 0)


if __name__ == "__main__":
    main(sys.argv[1:] or ["fila"])
