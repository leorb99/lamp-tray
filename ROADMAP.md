# Plano de desenvolvimento

## Como trabalhamos

- Um branch por item (`feat/...`, `fix/...`, `chore/...`), aberto como PR para o `main`.
- Commits pequenos, em português, no imperativo ("Adiciona…", "Corrige…").
- Só fazemos merge com o CI verde (ruff + pytest).
- Toda funcionalidade é testável com `--fake`, sem a lâmpada. Usamos a lâmpada real só para a validação final.
- Segredos (`config.json`, arquivos do wizard) nunca entram no repositório.
- O `CLAUDE.md` é atualizado quando a arquitetura muda.

## Fase 0: Fundação ✅

Vem antes das funcionalidades, porque hoje o `lamp.py` faz tudo quando é importado e não dá para testá-lo.

1. **`pyproject.toml`** com as dependências, o comando de execução `lamp-tray` e a configuração do ruff e do pytest. Ele substitui o `requirements.txt`.
2. **Dividir em pacote** `lamp_tray/`:
   - `config.py`: carrega e valida o config.
   - `device.py`: a classe `Lamp`, que envolve o tinytuya, o `FakeLamp` e o worker em segundo plano.
   - `state.py`: o estado e as contas de cor e brilho, em Python puro, sem Qt.
   - `controller.py`: as ações (ligar, cor, brilho…) que atualizam o estado e enviam os comandos, sem Qt.
   - `tray.py`: o menu e o ícone.
   - `__main__.py`: a função `main()`. Nada roda quando o módulo é importado.
3. **`logging`** no lugar de `print`, com `--debug` para mostrar mais detalhes.
4. **Testes (pytest)** para o estado, as contas de cor e os comandos enviados (usando um `FakeLamp` que grava as chamadas).
5. **ruff** (lint + formatação) e **GitHub Actions** rodando ruff + pytest em cada PR.

## Fase 1: Sincronizar com a lâmpada real ✅

Os DPS são os códigos numerados que a lâmpada usa para expor cada função (dados do `devices.json`):

| DPS | Função | Valores |
|---|---|---|
| 20 | ligada | bool |
| 21 | modo | `white` / `colour` / `scene` / `music` |
| 22 | brilho (branco) | 10–1000 |
| 23 | temperatura | 0–1000 |
| 24 | cor | HSV em hex (`hhhhssssvvvv`) |
| 25 | cena | dados da cena |
| 26 | timer para desligar | segundos |

1. **Ler o estado ao abrir o app** (`status()`) e preencher o `state`. Isso elimina o estado inicial "desconhecido".
2. **Sincronização contínua**: uma consulta a cada 5 s (a atualização instantânea está na Fase 3). A atualização é entregue à interface por um signal do Qt, nunca mexendo no Qt a partir da thread de rede.
3. **Lâmpada offline**: ícone e tooltip indicam "sem conexão", com tentativas de reconexão com espera crescente (backoff).
4. **Brilho em modo cor pelo V do HSV** (DPS 24), em vez de escalar o RGB. Assim as cores não perdem saturação.

## Fase 2: Usabilidade ✅ (menos o item 1)

1. Rolagem do mouse para o brilho: feita na janelinha (rolar em qualquer ponto dela). No ícone em si não dá com o `QSystemTrayIcon`: o Plasma envia a rolagem (StatusNotifierItem `Scroll`), mas o Qt a descarta. Exigiria implementar o ícone da bandeja por conta própria via D-Bus.
2. Marcar no menu a cor, o branco e o brilho atuais.
3. Tooltip com o estado atual ("Azul · 50%").
4. Abrir junto com o sistema: arquivo `.desktop` em `~/.config/autostart`, sempre ativo, sem opção na interface. O app recria o arquivo a cada início (exceto com `--fake`).
5. Janelinha ao clicar no ícone, com ligar/desligar, brilho (slider + rolagem), brancos e cores. No KDE/Wayland, um script do KWin a posiciona junto ao ícone. O brilho saiu do menu.
6. Clique do meio (ou toque com 3 dedos no touchpad) liga/desliga.

## Fase 3: Extras

1. **Atualização instantânea**: manter a conexão local aberta para a lâmpada avisar cada mudança (como o `tinytuya monitor`), com heartbeat e reconexão automática. Os comandos passam pela mesma conexão, porque algumas lâmpadas aceitam só uma conexão local. A consulta periódica continua como reserva quando a conexão cair.
2. Timer para desligar usando o countdown nativo (DPS 26). Funciona mesmo com o app fechado.
3. Cenas do usuário (cor + brilho) salvas em `~/.config/lampada/`.
4. Cenas nativas da lâmpada (DPS 25), se valer a pena.
