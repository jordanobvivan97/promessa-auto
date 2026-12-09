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


if __name__ == "__main__":
    main()


# ----------------------------------------------------------------------------------------------
# Mistura de formatos automática (quantos reels e quantos carrosséis por dia)
# ----------------------------------------------------------------------------------------------
MISTURA_JANELA = 21      # compara só posts do mesmo período, para a época não confundir o formato
MISTURA_INTERVALO = 14   # dias mínimos entre duas mudanças
MISTURA_MIN = 10         # posts de cada formato na janela


def decidir_mistura(hoje=None):
    """Grava metricas/mistura.json com reels_por_dia. Muda no máximo 1 por avaliação, sempre deixando
    pelo menos 1 reel e 1 carrossel por dia (os dois continuam sendo testados)."""
    hoje = hoje or date.today()
    arq = RAIZ / "metricas" / "mistura.json"
    ant = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {}
    freio = RAIZ / "metricas" / "freio.json"
    marca = json.loads((RAIZ / "marca.json").read_text(encoding="utf-8"))
    total = (json.loads(freio.read_text(encoding="utf-8")) if freio.exists() else {}).get(
        "posts_por_dia", marca["posts_por_dia"])
    reels = ant.get("reels_por_dia", 1)
    reels = max(1, min(reels, total - 1))
    ultima = ant.get("ultima_mudanca")
    linhas = [r for r in carregar(hoje) if date.fromisoformat(r["data"]) >= hoje - timedelta(days=MISTURA_JANELA)]
    por = {t: [r for r in linhas if r.get("tipo") == t] for t in ("reel", "carrossel")}
    n_r, n_c = len(por["reel"]), len(por["carrossel"])
    info = {"reels": n_r, "carrosseis": n_c}
    motivo = f"amostra insuficiente: {n_r} reels e {n_c} carrosséis nos últimos {MISTURA_JANELA} dias (mínimo {MISTURA_MIN} de cada)"
    novo = reels
    if ultima and (hoje - date.fromisoformat(ultima)).days < MISTURA_INTERVALO:
        motivo = f"última mudança em {ultima}; próxima avaliação após {MISTURA_INTERVALO} dias"
    elif n_r >= MISTURA_MIN and n_c >= MISTURA_MIN:
        med = {t: {i: statistics.median(x[i] for x in rs) for i in ("alcance", "salvos_envios")}
               for t, rs in por.items()}
        info.update({f"mediana_{t}": v for t, v in med.items()})
        r, c = med["reel"], med["carrossel"]
        if c["alcance"] > 0 and (r["alcance"] - c["alcance"]) / c["alcance"] >= DIFERENCA_MIN \
                and r["salvos_envios"] >= c["salvos_envios"]:
            novo = min(total - 1, reels + 1)
            motivo = (f"reel com alcance mediano {r['alcance']:g} x {c['alcance']:g} do carrossel "
                      f"(+{(r['alcance'] - c['alcance']) / c['alcance']:.0%}) sem perder salvamentos/envios")
        elif r["alcance"] > 0 and (c["alcance"] - r["alcance"]) / r["alcance"] >= DIFERENCA_MIN \
                and c["salvos_envios"] >= r["salvos_envios"]:
            novo = max(1, reels - 1)
            motivo = (f"carrossel com alcance mediano {c['alcance']:g} x {r['alcance']:g} do reel "
                      f"(+{(c['alcance'] - r['alcance']) / r['alcance']:.0%}) sem perder salvamentos/envios")
        else:
            motivo = f"sem diferença de {DIFERENCA_MIN:.0%} entre reel e carrossel: mantém"
        if novo == reels and "mantém" not in motivo:
            motivo += " (já no limite de 1 de cada formato por dia)"
    mudou = novo != reels
    saida = {"atualizado_em": hoje.isoformat(), "posts_por_dia": total, "reels_por_dia": novo,
             "carrosseis_por_dia": total - novo, "mudou": mudou, "anterior": reels if mudou else ant.get("anterior"),
             "motivo": motivo, "amostra": info,
             "ultima_mudanca": hoje.isoformat() if mudou else ultima}
    arq.write_text(json.dumps(saida, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    print(f"Mistura: {total - novo} carrossel(éis) + {novo} reel(s) por dia; {motivo}")
    return saida
