# lamp-tray

Ícone na bandeja do sistema para controlar uma lâmpada RGB inteligente da Positivo (um dispositivo Tuya) **pela rede local**, sem passar pela nuvem nem pelo app do celular.

Feito para o KDE Plasma 6 no Wayland, mas funciona em qualquer ambiente com bandeja do sistema (no GNOME, com a extensão AppIndicator).

## O que faz

- **Clique esquerdo no ícone:** abre uma janelinha com:
  - ligar/desligar e o estado atual;
  - brilho (slider);
  - branco quente, neutro e frio;
  - 8 cores e um seletor para qualquer outra.
- **Rolar o mouse sobre a janelinha:** muda o brilho de 5 em 5%.
- **Clique do meio** (ou toque com três dedos no touchpad): liga/desliga.
- **Clique direito:** menu com as mesmas opções, menos o brilho.
- **Dica do ícone:** mostra o estado, por exemplo "Azul · 50%".
- **Ícone:** fica na cor da lâmpada e vira um contorno cinza quando ela está sem conexão.
- **Sincronização:** o estado é lido da lâmpada a cada 5 s, então mudanças feitas pelo app do celular ou pelo interruptor aparecem no ícone. Se a lâmpada cair, o app tenta reconectar com intervalos crescentes.
- **Início automático:** o app abre sozinho junto com a sessão.

No Plasma, a janelinha usa o fundo do tema atual (translúcido, como os popups da bandeja) e abre colada no painel, junto ao ícone.

## Requisitos

- Python 3.11 ou mais novo.
- PyQt6. Prefira o pacote da distribuição (no Fedora, `python3-pyqt6`): só ele carrega o tema do KDE (estilo Breeze, cores e ícones do sistema). O PyQt6 do pip também funciona, mas com o estilo Fusion.
- A lâmpada na mesma rede local, de preferência com IP fixo (reserva de DHCP no roteador).
- O `local_key` da lâmpada (veja abaixo).

## Instalação

```sh
git clone https://github.com/leorb99/lamp-tray.git
cd lamp-tray
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -e '.[dev]'
```

O `--system-site-packages` deixa o venv usar o PyQt6 da distribuição.

## Configuração

### 1. Obter o `local_key`

A lâmpada só aceita comandos locais criptografados com uma chave própria, o `local_key`. A chave vem da nuvem da Tuya, e só é preciso buscá-la uma vez:

1. Cadastre a lâmpada no app **Smart Life** (ou Tuya Smart).
2. Crie uma conta em [platform.tuya.com](https://platform.tuya.com) e um projeto **Cloud** na mesma região da sua conta do app.
3. No projeto:
   - ative o serviço **IoT Core** (a assinatura de teste é gratuita, mas expira e precisa ser renovada);
   - vincule a sua conta do Smart Life em *Devices → Link App Account*.
4. Rode o assistente do tinytuya com o *Access ID* e o *Access Secret* do projeto:
   ```sh
   .venv/bin/python -m tinytuya wizard
   ```
   Ele gera o `devices.json`, com o `id`, o `key` (o `local_key`) e a versão do protocolo de cada dispositivo.

Os arquivos gerados pelo assistente (`devices.json`, `tinytuya.json`, `tuya-raw.json`, `snapshot.json`) contêm segredos. Eles estão no `.gitignore`: nunca os coloque no repositório.

O `local_key` muda se a lâmpada for removida e cadastrada de novo no app. Nesse caso, rode o assistente outra vez.

### 2. Criar o arquivo de configuração

Crie `~/.config/lampada/config.json` com os dados da lâmpada:

```json
{"dev_id": "<id do devices.json>", "ip": "<IP da lâmpada>", "local_key": "<key do devices.json>", "version": 3.5}
```

Depois, deixe o arquivo legível só para você:

```sh
chmod 600 ~/.config/lampada/config.json
```

O parâmetro `--config` permite usar outro caminho.

## Uso

```sh
.venv/bin/lamp-tray            # ou: .venv/bin/python -m lamp_tray
.venv/bin/lamp-tray --debug    # logs detalhados (cada comando enviado)
.venv/bin/lamp-tray --fake     # sem lâmpada nem config: só registra os comandos no log
```

Na primeira execução, o app cria `~/.config/autostart/lamp-tray.desktop` para abrir junto com a sessão. A cada início, ele confere o arquivo e atualiza o caminho do Python se o venv mudou. Com `--fake`, ele não mexe nesse arquivo.

## Desenvolvimento

```sh
.venv/bin/python -m pytest                          # testes (não precisam de lâmpada nem de tela)
.venv/bin/ruff check . && .venv/bin/ruff format .   # lint e formatação
```

O CI (GitHub Actions) roda ruff e pytest em cada PR, com Python 3.11 e 3.13.

O fluxo de trabalho e as próximas etapas estão no [ROADMAP.md](ROADMAP.md). Por exemplo: atualização instantânea com conexão persistente, timer para desligar e cenas.

A arquitetura está descrita no [CLAUDE.md](CLAUDE.md). Resumindo:
- `state.py`, `controller.py`, `presets.py` e `device.py` são Python puro e são testados com uma lâmpada falsa (`FakeLamp`).
- Só a interface (`tray.py`, `overlay.py`, `theme.py`, `kwin.py`) usa Qt.
- Todos os comandos para a lâmpada passam por uma única thread em segundo plano, então a interface nunca trava esperando a rede.

## Limitações conhecidas

- **Rolagem sobre o ícone:** não muda o brilho. O Qt descarta esse evento do protocolo da bandeja (StatusNotifierItem), então a rolagem só funciona na janelinha.
- **Posicionamento da janelinha:** é feito por um script do KWin, porque no Wayland a janela não pode escolher onde aparece. Fora do KDE, quem decide é o compositor.
- **Sombra e desfoque:** a janelinha não tem a sombra nem o desfoque dos popups nativos do Plasma, porque eles dependem de protocolos do Wayland que o PyQt6 não acessa.
- **Atraso na sincronização:** mudanças feitas fora do app (celular, interruptor) aparecem em até 5 s.
