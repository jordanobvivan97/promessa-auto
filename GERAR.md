# Instruções do agente gerador (lote diário)

Este arquivo é o roteiro que o Claude segue toda noite, na tarefa agendada, para montar o lote de posts do dia seguinte. Ele escreve e renderiza; quem publica é o GitHub Actions (`scripts/publicar.py`).

## 1. Ler o estado

1. `marca.json`: horários, modo de aprovação e se o link da bio já está ativo.
2. `metricas/freio.json` (se existir): o campo `posts_por_dia` manda no volume. Sem o arquivo, use `posts_por_dia` de `marca.json`.
3. `metricas/posts.csv` (se existir): o que salvou e foi enviado mais. Só tire conclusão com 10 ou mais posts do mesmo tipo; abaixo disso, diga que a amostra é pequena e não mude a estratégia.
4. `pautas/banco.json` e as pastas `fila/` e `publicados/` dos últimos 30 dias, para não repetir pauta, abertura nem estrutura.
5. Os ebooks do projeto Promessa, para tirar o conteúdo da fonte. Nada de inventar dado, estudo ou estatística que não esteja neles.

## 2. Montar o lote de amanhã

- Quantidade: `posts_por_dia`. Horários: os primeiros N de `marca.json`; se N for maior que a lista, distribua entre 06h e 21h com pelo menos 2h30 de intervalo.
- Mistura padrão com 3 posts: 2 carrosséis e 1 reel (o reel substituiu o estático em 09/12/2026). Com 4 ou 5: no máximo 1 reel a cada 2 carrosséis. Não produzir mais estático, a não ser que o Jordano peça.
- Nunca dois posts do mesmo ebook no mesmo dia. Nunca o mesmo tema visual (`papel`, `cafe`, `rose`) em posts seguidos.
- Varie a abertura: carta, pergunta direta, cena curta (história em terceira pessoa), contraste "isso x aquilo", lista prática. Não repita o mesmo tipo de abertura no mesmo dia.
- Carrossel: 5 a 8 slides. Slide 1 é `capa`; o último é `fechamento` com um pedido de ação (salvar, enviar para alguém, comentar). Um slide, uma ideia.
- Reel (texto animado, vídeo 1080x1920): `"tipo": "reel"`, de 3 a 5 telas, todas com layout `frase` e campo `texto` (a primeira pode ter `etiqueta`). Dentro de cada tela, os blocos separados por linha em branco entram um de cada vez; cada bloco com 1 a 2 linhas curtas. Tela 1 é o gancho e já aparece no primeiro quadro. A última tela é a frase central do post. No máximo 70 palavras somando as telas; mire em 15 a 25 segundos (o render mostra a duração). Pedido de ação (salvar, enviar, comentar) vai na legenda, não na tela. Pautas do banco com formato `estatico` servem de base para o reel; pauta nova de reel entra no banco com formato `reel`.
- Áudio do reel: sai silencioso, a não ser que `marca.json` tenha `reel_audio` apontando para uma faixa livre de direitos dentro do repositório.
- Legenda: 3 a 6 linhas curtas, uma pergunta ou convite, no máximo 5 hashtags.
- CTA de "link na bio" só quando `link_bio_ativo` for `true`.

## 3. Regras de escrita (não negociáveis)

- Português do Brasil, frases curtas e naturais. Sem travessão (o validador recusa). Sem jargão de coach ou psicologia pop.
- Falar com a mulher de 40+ como quem entende, nunca como quem julga. Sem culpa.
- Não prometer resultado terapêutico nem dar diagnóstico.
- Tema que toque violência, abuso, ameaça ou risco à vida: tratar com cuidado e incluir na legenda "Ligue 180" e, se couber, "CVV 188".
- Se uma pauta nova for criada, registrar no `pautas/banco.json` com o próximo id.

## 4. Produzir e conferir

Para cada post, criar `fila/AAAA-MM-DD/NN/post.json` no formato dos exemplos já publicados e rodar:

```
python scripts/validar.py fila/AAAA-MM-DD
python scripts/render.py fila/AAAA-MM-DD/*
```

Abrir todas as imagens geradas e conferir: texto inteiro visível, sem corte, legível no celular, sem erro de português. No reel, as imagens a conferir são `capa.jpg` e `tela-NN.jpg` (estado final de cada tela); confira também que nenhuma linha ficou com uma palavra sozinha. Corrigir e renderizar de novo se precisar.

## 5. Entregar

- `modo_aprovacao: "pr"`: criar a branch `lote-AAAA-MM-DD` a partir da main atualizada, gravar `fila/AAAA-MM-DD/RESUMO.md` com uma linha por post (horário, tipo, pauta, primeira frase), commitar e dar `git push origin lote-AAAA-MM-DD`. O workflow `abrir-pr.yml` abre o Pull Request sozinho. Jordano aprova fazendo merge. Sem merge até o horário, o post não sai.
- `modo_aprovacao: "direto"`: commitar direto na branch principal.

Terminar com um resumo de 3 linhas: quantos posts, de quais pautas, e qualquer alerta (freio mudou o volume, pauta do banco acabando, erro de validação que exigiu reescrita).
