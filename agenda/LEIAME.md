# Agenda de posts

O GitHub Actions roda `agenda/postar.py` a cada 30 minutos, nos minutos 7 e 37 de cada hora (e quando você clica em "Run workflow"). Ele lê `agenda/grade.json`, posta no Instagram @usexero.se o que já passou da hora e ainda não consta em `agenda/publicados.json`, e grava o registro no repositório. O Mac pode ficar desligado.

## Pôr um item

1. Coloque os JPEG em `agenda/AAAA-MM-DD/` e envie ao GitHub junto com a grade (a Meta lê a imagem pelo link do commit).
2. Acrescente em `grade.json`:

```json
{"id": "2026-12-07-feed-exemplo", "quando": "2026-12-07T19:00:00-03:00", "tipo": "carrossel",
 "imagens": ["agenda/2026-12-07/1.jpg", "agenda/2026-12-07/2.jpg"], "legenda": "Texto #hashtag", "alt": "Descrição da primeira imagem"}
```

- `tipo`: `carrossel` (2 a 10 imagens), `imagem` (1) ou `story` (1; um story por item). Legenda é obrigatória, menos no story. `alt` é opcional.
- `id` é único e nunca muda depois de publicado.
- Antes de enviar, confira: `python3 agenda/postar.py --ensaio` (não chama a Meta).

## Horário e fuso

`quando` sempre com fuso. Aracaju é `-03:00`, então `19:00:00-03:00` é 19h daqui. O GitHub costuma atrasar o agendador alguns minutos, mais ainda na hora cheia, que é pico; por isso o robô roda nos minutos 7 e 37, e um item das 19h sai por volta das 19h07. Item com mais de 6 horas de atraso não é postado: fica anotado em `publicados.json` como `"pulado": "atraso"`. Para repostar, apague essa linha e ajuste o `quando`.

## Pausar

- Desligar tudo: GitHub, aba Actions, workflow "agenda", menu "...", "Disable workflow".
- Ou esvaziar a grade (`[]`).
- O GitHub também desliga sozinho um agendamento de repositório parado por 60 dias; os commits "agenda: publicados" contam como atividade.

## Segredo

O token fica no segredo `IG_TOKEN` do repositório (Settings, Secrets and variables, Actions). Nunca vai para arquivo.

## Se falhar

O job fica vermelho e o log diz o passo e a mensagem da Meta. Um item com erro não trava os outros. Item que falhou antes de publicar tenta de novo na próxima rodada (até passar 6 h do horário).
