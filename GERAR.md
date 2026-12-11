# Instruções do agente gerador (lote diário)

Este arquivo é o roteiro que o Claude segue toda noite, na tarefa agendada, para montar o lote de posts do dia seguinte. Ele escreve e renderiza; quem publica é o GitHub Actions (`scripts/publicar.py`).

## 1. Ler o estado

1. `marca.json`: horários, modo de aprovação e se o link da bio já está ativo.
2. `metricas/freio.json` (se existir): o campo `posts_por_dia` manda no volume. Sem o arquivo, use `posts_por_dia` de `marca.json`.
3. `metricas/comparativo.json` (gerado todo dia pelo GitHub junto com as métricas): compara formato, horário, CTA, cor e ebook em alcance e em salvamentos + envios, só com grupos de 10+ posts e diferença de 30%+. Se a lista `conclusoes` trouxer algo que o RESUMO.md do lote anterior ainda não citou, inclua no resumo final e na notificação como SUGESTÃO ("Métricas: ..."), com os números. Nunca mude sozinho a mistura de formatos, os horários, os CTAs ou as regras por causa disso: quem decide é o Jordano. Sem conclusão nova, não fale de métricas. `metricas/posts.csv` traz os números por post (testes e reposts marcados em `teste`).
4. Reels dos últimos 2 dias: se algum `publicados/*/*/publicado.json` tiver `"aviso"` ou algum reel da fila de hoje não tiver `narrado.json`, a narração falhou (chave, crédito ou voz do ElevenLabs): avise no resumo final.
5. `pautas/banco.json` e as pastas `fila/` e `publicados/` dos últimos 30 dias, para não repetir pauta, abertura nem estrutura.
6. Os ebooks do projeto Promessa, para tirar o conteúdo da fonte. Nada de inventar dado, estudo ou estatística que não esteja neles.

## 2. Montar o lote de amanhã

- Quantidade: `posts_por_dia`. Horários: os primeiros N de `marca.json`; se N for maior que a lista, distribua entre 06h e 21h com pelo menos 2h30 de intervalo.
- Mistura de formatos (carrossel, reel e estático): rode `python scripts/comparar.py --mistura AAAA-MM-DD` com a data do lote; ele diz quantos de cada formato o dia leva, e o validador recusa o lote se não bater. Quem decide é o `metricas/mistura.json`, que o GitHub reavalia sozinho a cada 14 dias comparando os formatos no mesmo período (21 dias, 10+ posts de cada): o de maior alcance mediano ganha 1 post por dia do pior, se estiver 30%+ acima sem perder salvamentos/envios. Sempre fica pelo menos 1 carrossel e 1 reel. Enquanto o estático estiver zerado, ele entra em dias alternados no lugar de 1 carrossel (teste, para gerar dados). Se `mudou` for true e o lote anterior ainda não citou, avise no resumo e na notificação ("Formato: agora ..., porque ...").
- Nunca dois posts do mesmo ebook no mesmo dia. Nunca o mesmo tema visual (`papel`, `cafe`, `rose`) em posts seguidos.
- Varie a abertura: carta, pergunta direta, cena curta (história em terceira pessoa), contraste "isso x aquilo", lista prática. Não repita o mesmo tipo de abertura no mesmo dia.
- Carrossel: 5 a 8 slides. Slide 1 é `capa`; o último é `fechamento` com um pedido de ação (salvar, enviar para alguém, comentar). Um slide, uma ideia.
- Relato (obrigatório, pelo menos 1 por dia a partir do lote de 2026-12-12; o validador recusa o lote sem ele): é um carrossel (ou o estático, nos dias em que ele entra) com fundo branco e letra de mão, inspirado nos posts de desabafo que circulam no Instagram. Não muda a mistura de formatos: ocupa um dos carrosséis do dia. No post.json: `"tema": "branco"` (exclusivo dele) e todos os slides com `"layout": "relato"` e só o campo `texto`. Carrossel de 3 a 6 slides.
  - Slide 1 é a história inteira, de 45 a 75 palavras: uma cena do dia a dia narrada em primeira pessoa (dela, ou dele vendo ela mudar), com uma virada no fim em que ela escolhe a si mesma. A virada é o gancho; nada de título nem etiqueta.
  - Slides do meio: o que ela percebeu, em frases curtas, ligado ao conteúdo do ebook da pauta. Um slide, uma ideia.
  - Último slide: pedido de ação (salvar, enviar, comentar) e o CTA, como no `fechamento`.
  - É história ilustrativa, escrita a partir do ebook: nunca apresentar como real, "relato de seguidora" ou "aconteceu de verdade" (o validador recusa essas expressões), sem nomes de pessoas. Registrar no `observacao_interna` que a cena é ilustrativa e de que trecho do ebook ela sai.
  - Sem tom de vingança, revanche ou humilhação do outro; a virada é ela voltando para si. Conta como abertura "cena curta": no mesmo dia, os outros posts usam outros tipos de abertura.
  - Na regra de não repetir tema visual seguido, `branco` conta como tema.
- Estático: um slide `frase`, até cerca de 25 palavras, com `etiqueta` e `assinatura` curtas; o CTA vai só na legenda.
- Reel (texto animado, vídeo 1080x1920): `"tipo": "reel"`, de 3 a 5 telas, todas com layout `frase` e campo `texto` (a primeira pode ter `etiqueta`). Dentro de cada tela, os blocos separados por linha em branco entram um de cada vez; cada bloco com 1 a 2 linhas curtas. Tela 1 é o gancho e já aparece no primeiro quadro. A última tela é a frase central do post. No máximo 70 palavras somando as telas; mire em 15 a 25 segundos (o render mostra a duração). Pedido de ação (salvar, enviar, comentar) vai na legenda, não na tela. Pautas do banco com formato `estatico` servem de base para o reel; pauta nova de reel entra no banco com formato `reel`.
- Narração do reel: com `reel_voz.ativo` em `marca.json`, o texto de cada tela é lido pela voz da Fernanda (ElevenLabs). A narração NÃO roda nesta sessão: depois do push, o workflow `narrar.yml` do GitHub gera a voz, remonta o `reel.mp4` no tempo da fala e grava `narrado.json`. Por isso o texto da tela precisa soar bem em voz alta: escrever como se fala, sem "x" de contraste, sem abreviação, sem símbolo, sem emoji. A `etiqueta` não é narrada. Se a narração não ficar pronta até 60 min depois do horário, o publicador solta o reel sem voz e grava `"aviso"` no `publicado.json`.
- Trilha: `reel_audio` em `marca.json` (opcional) aponta para uma faixa livre de direitos no repositório; com narração ela entra bem baixa.
- Legenda: 3 a 6 linhas curtas, uma pergunta ou convite, no máximo 5 hashtags.
- CTA obrigatório no fim de todo post, revezando os 4 textos da lista `ctas` em `marca.json`, em ordem (0, 1, 2, 3, 0...): cada post usa o próximo depois do último post da fila (por dia e horário) e grava o índice no campo `"cta"` do post.json. O validador recusa CTA faltando ou fora da ordem (tem que ser o seguinte ao do post anterior). Onde vai: carrossel, no texto do slide `fechamento` depois do pedido de ação; reel, numa última tela só com ele (também narrada); legenda, última linha antes das hashtags (estático só na legenda). Fora de vídeo (carrossel e estático), "nesse vídeo" vira "nesse post". Emoji (o 🤍 do CTA 2) só na legenda: nos slides e telas, escreva sem ele. Quebre o CTA em linhas curtas no slide. CTA de link só vale enquanto `link_bio_ativo` for `true`.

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
