"""Compara o desempenho dos posts por formato, horário, CTA, tema visual e ebook.

Lê metricas/posts.csv (gerado pelo metricas.py) e grava:
- metricas/comparativo.json  (para o agente da noite)
- metricas/comparativo.md    (para o Jordano ler)

Nada aqui muda a estratégia: só aponta diferenças. A decisão é do Jordano.

Regras para concluir algo (evita tirar conclusão de ruído):
- só posts dos últimos JANELA_DIAS dias, com pelo menos 2 dias de publicados (alcance maduro);
- só grupos com pelo menos MIN_POSTS posts entram na comparação;
- só vira conclusão se o melhor grupo superar o segundo em pelo menos DIFERENCA_MIN na mediana.

Uso: python scripts/comparar.py
"""
import csv
import json
import statistics
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
JANELA_DIAS = 60
MIN_POSTS = 10
DIFERENCA_MIN = 0.30

DIMENSOES = {
    "tipo": "formato",
    "horario": "horário",
    "cta": "CTA",
    "tema": "cor",
    "ebook": "ebook",
}
INDICADORES = {
    "alcance": "alcance",
    "salvos_envios": "salvamentos + envios",
}


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def carregar(hoje):
    arq = RAIZ / "metricas" / "posts.csv"
    if not arq.exists():
        return []
    ini, fim = hoje - timedelta(days=JANELA_DIAS), hoje - timedelta(days=2)
    linhas = []
    for r in csv.DictReader(open(arq, encoding="utf-8")):
        try:
            d = date.fromisoformat(r["data"])
        except ValueError:
            continue
        alc = num(r.get("reach"))
        if not (ini <= d <= fim) or alc is None or r.get("teste"):  # testes e reposts não contam
            continue
        r["alcance"] = alc
        r["salvos_envios"] = (num(r.get("saved")) or 0) + (num(r.get("shares")) or 0)
        linhas.append(r)
    return linhas


def nomes_cta():
    marca = json.loads((RAIZ / "marca.json").read_text(encoding="utf-8"))
    return {str(i): c for i, c in enumerate(marca.get("ctas", []))}


def comparar(linhas):
    ctas = nomes_cta()
    resultado, conclusoes = {}, []
    for dim, rotulo in DIMENSOES.items():
        grupos = {}
        for r in linhas:
            v = (r.get(dim) or "").strip()
            if v:
                grupos.setdefault(v, []).append(r)
        tabela = []
        for v, rs in sorted(grupos.items()):
            item = {"valor": v, "posts": len(rs)}
            if dim == "cta":
                item["texto"] = ctas.get(v, "")
            for ind in INDICADORES:
                item[f"mediana_{ind}"] = round(statistics.median(x[ind] for x in rs), 1)
            tabela.append(item)
        resultado[dim] = tabela
        validos = [t for t in tabela if t["posts"] >= MIN_POSTS]
        if len(validos) < 2:
            continue
        for ind, nome_ind in INDICADORES.items():
            ordem = sorted(validos, key=lambda t: t[f"mediana_{ind}"], reverse=True)
            a, b = ordem[0], ordem[1]
            va, vb = a[f"mediana_{ind}"], b[f"mediana_{ind}"]
            if vb > 0 and (va - vb) / vb >= DIFERENCA_MIN and va - vb >= 2:
                desc = f"{rotulo} {a['valor']}" + (f" (\"{a['texto']}\")" if a.get("texto") else "")
                conclusoes.append({
                    "id": f"{dim}:{ind}:{a['valor']}",
                    "texto": (f"Em {nome_ind}, {desc} está {(va - vb) / vb:.0%} acima do segundo melhor "
                              f"({b['valor']}): mediana {va:g} x {vb:g}, com {a['posts']} e {b['posts']} posts."),
                })
    return resultado, conclusoes


def escrever(hoje, linhas, resultado, conclusoes):
    saida = {"gerado_em": hoje.isoformat(), "janela_dias": JANELA_DIAS, "posts_na_janela": len(linhas),
             "min_posts_por_grupo": MIN_POSTS, "diferenca_min": DIFERENCA_MIN,
             "conclusoes": conclusoes, "grupos": resultado}
    (RAIZ / "metricas" / "comparativo.json").write_text(json.dumps(saida, ensure_ascii=False, indent=2),
                                                        encoding="utf-8")
    md = [f"# Comparativo de desempenho ({hoje.isoformat()})", "",
          f"Últimos {JANELA_DIAS} dias, {len(linhas)} posts com alcance maduro. "
          f"Grupo só entra na comparação com {MIN_POSTS}+ posts; diferença só conta a partir de "
          f"{DIFERENCA_MIN:.0%} na mediana. Sugestões, não mudanças automáticas.", ""]
    md += ["## Conclusões", ""]
    md += [f"- {c['texto']}" for c in conclusoes] or ["- Nenhuma diferença clara com a amostra atual."]
    for dim, rotulo in DIMENSOES.items():
        md += ["", f"## Por {rotulo}", "", "| Grupo | Posts | Alcance (mediana) | Salvos + envios (mediana) |",
               "|---|---|---|---|"]
        for t in resultado.get(dim, []):
            nome = t["valor"] + (f" ({t['texto']})" if t.get("texto") else "")
            aviso = "" if t["posts"] >= MIN_POSTS else " (amostra pequena)"
            md.append(f"| {nome}{aviso} | {t['posts']} | {t['mediana_alcance']:g} | {t['mediana_salvos_envios']:g} |")
    (RAIZ / "metricas" / "comparativo.md").write_text("\n".join(md) + "\n", encoding="utf-8")


def main(hoje=None):
    hoje = hoje or date.today()
    linhas = carregar(hoje)
    resultado, conclusoes = comparar(linhas)
    escrever(hoje, linhas, resultado, conclusoes)
    print(f"Comparativo: {len(linhas)} posts, {len(conclusoes)} conclusão(ões)")
    for c in conclusoes:
        print(" -", c["texto"])





# ----------------------------------------------------------------------------------------------
# Mistura de formatos automática (carrossel, reel e estático)
# ----------------------------------------------------------------------------------------------
MISTURA_JANELA = 21      # compara só posts do mesmo período, para a época não confundir o formato
MISTURA_INTERVALO = 14   # dias mínimos entre duas mudanças
MISTURA_MIN = 10         # posts de cada formato na janela para ele entrar na decisão
FORMATOS = ("carrossel", "reel", "estatico")
MINIMO = {"carrossel": 1, "reel": 1, "estatico": 0}
VALE_A_PARTIR_DE = "2026-12-10"


def _total():
    marca = json.loads((RAIZ / "marca.json").read_text(encoding="utf-8"))
    freio = RAIZ / "metricas" / "freio.json"
    return (json.loads(freio.read_text(encoding="utf-8")) if freio.exists() else {}).get(
        "posts_por_dia", marca["posts_por_dia"])


def _ajustar(base, total):
    """Garante soma = total e os mínimos; o que sobra ou falta sai/entra no carrossel."""
    q = {f: max(MINIMO[f], int(base.get(f, MINIMO[f]))) for f in ("reel", "estatico")}
    while q["reel"] + q["estatico"] > total - MINIMO["carrossel"]:
        if q["estatico"] > MINIMO["estatico"]:
            q["estatico"] -= 1
        elif q["reel"] > MINIMO["reel"]:
            q["reel"] -= 1
        else:
            break
    q["carrossel"] = total - q["reel"] - q["estatico"]
    return q


def mistura_do_dia(dia):
    """Quantos posts de cada formato o lote do dia `dia` (date ou 'AAAA-MM-DD') deve ter.
    Enquanto o estático estiver zerado, ele aparece em dias alternados (teste), no lugar de 1 carrossel
    (ou de 1 reel, se só houver 1 carrossel), para continuar gerando dados."""
    if isinstance(dia, str):
        dia = date.fromisoformat(dia)
    arq = RAIZ / "metricas" / "mistura.json"
    base = json.loads(arq.read_text(encoding="utf-8")).get("por_dia", {}) if arq.exists() else {}
    q = _ajustar(base or {"reel": 1, "estatico": 0}, _total())
    if q["estatico"] == 0 and dia.toordinal() % 2 == 0:
        alvo = "carrossel" if q["carrossel"] >= max(2, q["reel"]) else "reel"
        if q[alvo] > 1:
            q[alvo] -= 1
            q["estatico"] = 1
        elif q["carrossel"] + q["reel"] > 2:
            q["carrossel" if q["carrossel"] > 1 else "reel"] -= 1
            q["estatico"] = 1
    return q


def decidir_mistura(hoje=None):
    """Reavalia a mistura a cada MISTURA_INTERVALO dias. Compara os formatos com MISTURA_MIN+ posts
    na janela: o de maior alcance mediano ganha 1 post por dia do de menor, se estiver DIFERENCA_MIN
    acima e não perder em salvamentos + envios. Uma mudança por avaliação; mínimos respeitados."""
    hoje = hoje or date.today()
    arq = RAIZ / "metricas" / "mistura.json"
    ant = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {}
    total = _total()
    atual = _ajustar(ant.get("por_dia") or {"reel": 1, "estatico": 0}, total)
    ultima = ant.get("ultima_mudanca")
    linhas = [r for r in carregar(hoje) if date.fromisoformat(r["data"]) >= hoje - timedelta(days=MISTURA_JANELA)]
    amostra = {f: len([r for r in linhas if r.get("tipo") == f]) for f in FORMATOS}
    medianas = {}
    for f in FORMATOS:
        rs = [r for r in linhas if r.get("tipo") == f]
        if len(rs) >= MISTURA_MIN:
            medianas[f] = {i: statistics.median(x[i] for x in rs) for i in ("alcance", "salvos_envios")}
    novo, motivo = dict(atual), ""
    if ultima and (hoje - date.fromisoformat(ultima)).days < MISTURA_INTERVALO:
        motivo = f"última mudança em {ultima}; próxima avaliação após {MISTURA_INTERVALO} dias"
    elif len(medianas) < 2:
        motivo = (f"amostra insuficiente nos últimos {MISTURA_JANELA} dias: "
                  + ", ".join(f"{amostra[f]} {f}" for f in FORMATOS) + f" (mínimo {MISTURA_MIN} de cada para comparar)")
    else:
        ordem = sorted(medianas, key=lambda f: medianas[f]["alcance"], reverse=True)
        melhor, pior = ordem[0], ordem[-1]
        m, p = medianas[melhor], medianas[pior]
        ganho = (m["alcance"] - p["alcance"]) / p["alcance"] if p["alcance"] > 0 else 0
        if ganho >= DIFERENCA_MIN and m["salvos_envios"] >= p["salvos_envios"]:
            doador = pior if atual[pior] > MINIMO[pior] else None
            if doador is None:  # o pior já está no mínimo: tira do intermediário, se houver
                meio = [f for f in ordem[1:-1] if atual[f] > MINIMO[f]]
                doador = meio[0] if meio else None
            if doador:
                novo[doador] -= 1
                novo[melhor] += 1
                motivo = (f"{melhor} com alcance mediano {m['alcance']:g} x {p['alcance']:g} de {pior} "
                          f"(+{ganho:.0%}) sem perder salvamentos/envios: {melhor} ganha 1 post de {doador}")
            else:
                motivo = f"{melhor} está melhor (+{ganho:.0%} sobre {pior}), mas os outros já estão no mínimo"
        else:
            motivo = f"sem diferença de {DIFERENCA_MIN:.0%} com salvamentos/envios entre os formatos: mantém"
    novo = _ajustar(novo, total)
    mudou = novo != atual
    saida = {"atualizado_em": hoje.isoformat(), "vale_a_partir_de": VALE_A_PARTIR_DE, "posts_por_dia": total,
             "por_dia": novo, "estatico_em_teste": novo["estatico"] == 0, "mudou": mudou,
             "anterior": atual if mudou else ant.get("anterior"), "motivo": motivo,
             "amostra": amostra, "medianas": medianas, "ultima_mudanca": hoje.isoformat() if mudou else ultima}
    arq.write_text(json.dumps(saida, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    print(f"Mistura: {novo}; {motivo}")
    return saida


if __name__ == "__main__":
    import sys
    if len(sys.argv) == 3 and sys.argv[1] == "--mistura":
        print(json.dumps(mistura_do_dia(sys.argv[2]), ensure_ascii=False))
    else:
        main()
