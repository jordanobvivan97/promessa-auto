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
