<p align="center">
  <img src="icone.png" alt="fisher's friend" width="96">
</p>

<h1 align="center">fisher's friend</h1>

<p align="center">
  Seu auxiliar de pesca para o chat da Twitch.<br>
  Pesca, embarca em frotas, aceita duelos e aproveita eventos por você.
</p>

---

## O que ele faz

O programa entra no chat de um canal usando a **sua conta** e reage às mensagens do bot de jogo (feito para o **TwishGameBot**), enviando os comandos certos na hora certa:

| Situação no chat | O que o programa envia |
|---|---|
| Passou o cooldown da sua vara | `$pescar` |
| Uma frota foi aberta | `$embarcar` (espera de 1 a 30 s; não embarca se você já estiver em expedição) |
| A frota zarpou e citou o seu nick | `$pescar` (cooldown resetado) e começa a contar a expedição |
| Cooldown resetado, evento que reseta ou invasão pirata | `$pescar` |
| Maré turbo começou | `$pescar` + cooldown pela metade por 10 min |
| Venda turbinada começou | `$vender todos`, num momento aleatório de até 4 min |
| Sua mochila encheu | vende por raridade e depois `$pescar` (veja abaixo) |
| Um torneio foi aberto | `$entrar` e depois `$pescar` (não entra se você estiver em expedição) |
| Alguém te desafiou para um duelo | `$aceitar` |
| Seu duelo foi confirmado | `$pescar` |
| A loja entrou em desconto | `$comprar <item> <quantidade>` (opcional, você escolhe o item) |

### Detalhes que ele respeita

- **Expedição:** quando uma frota zarpa com você, a expedição dura **30 minutos** a partir dessa mensagem. Nesse período ele não embarca em outras frotas nem entra em torneios. A maré turbo ainda reseta o seu cooldown, mas o cooldown reduzido não vale: o próximo `$pescar` segue o tempo normal da vara.
- **Só reage ao que é seu:** frota que zarpou sem você, mochila cheia de outra pessoa e duelos de terceiros são ignorados. Uma mensagem de "resetado" que marca só outra pessoa (por exemplo, uma doação) também não conta.
- **Sem repetição:** cada evento tem um tempo mínimo entre envios, para não mandar o mesmo comando duas vezes.
- **Atrasos aleatórios:** os comandos saem com pequenos atrasos diferentes a cada vez, para não enviar tudo no mesmo instante.

### Mochila cheia: vender por raridade

O objetivo é guardar os peixes de maior raridade para a venda turbinada, que paga mais. Por isso o programa não vende tudo de uma vez:

1. Envia `$vender comum` e, cerca de 2 segundos depois, `$pescar`.
2. Se o bot responder "quantidade inválida" (não há peixe daquela raridade), tenta `$vender incomum` e depois `$vender raro`.
3. Se ainda assim não vendeu, tenta comum e incomum mais uma vez.
4. Como último recurso, usa `$vender todos`.
5. Se nem isso vender nada, avisa no log e espera cerca de 10 minutos antes de tentar de novo.

Na venda turbinada, o programa usa `$vender todos`.

### Compra no desconto da loja

No cartão **Compra no desconto da loja** você liga a opção, escreve o nome ou id do item e escolhe a quantidade. Quando o bot anunciar o desconto, o programa envia `$comprar item quantidade`. A opção vem desligada, e as suas escolhas ficam salvas.

## Como usar

> Funciona no **Windows**. Não precisa instalar Python.

1. Baixe o `FishersFriend.exe` na página de [**Releases**](../../releases).
2. Abra o programa.
   Se o Windows mostrar *"O Windows protegeu o computador"*, clique em **Mais informações** e depois em **Executar assim mesmo**. Isso acontece com qualquer programa novo sem assinatura digital.
3. Clique em **Entrar com a Twitch**. O navegador abre, você entra na sua conta e clica em **Ativar**. Não precisa copiar token nenhum.
4. Digite o **canal** onde quer pescar e confira o **nome do bot** do canal.
5. Escolha a **vara** que você está usando.
6. Ligue ou desligue as **funções** que quiser: pescar automático, frota, venda turbinada, mochila cheia, torneio e duelo. A maré turbo e os resets de cooldown ficam sempre ativos.
7. Se quiser comprar algo no desconto da loja, configure o cartão de compra.
8. Clique em **Conectar**, no canto superior direito da janela.

O painel **Agora** mostra, em contagem regressiva, o próximo `$pescar`, a maré turbo, a expedição e a venda agendada. O log mostra o que foi enviado (em verde), o chat (em cinza) e avisos (em dourado ou vermelho). A janela se adapta a telas pequenas.

### Varas e cooldowns

Ao escolher a vara, o intervalo entre as pescas muda sozinho.

| Vara | Cooldown |
|---|---|
| Vara de bambu | 10 min |
| Vara de madeira reforçada | 9 min |
| Vara de fibra de vidro | 8 min |
| Vara de aço | 7 min |
| Vara de carbono | 6 min |
| Vara encantada | 5 min |
| Vara abissal | 4 min |
| Vara lendária | 3 min |
| Vara njord | 2 min |

Também dá para usar **Tempo personalizado** e digitar o cooldown em segundos.

## Login e privacidade

- O login é o **oficial da Twitch** (autorização por código no navegador). O programa nunca vê a sua senha.
- As permissões pedidas são apenas **ler e enviar mensagens no chat** (`chat:read` e `chat:edit`).
- O token fica **só no seu computador**, em `%APPDATA%\FishersFriend\config.json`. Ele não vai junto com o programa e não é enviado para ninguém além da Twitch.
- O token é renovado automaticamente. Se você ficar cerca de 30 dias sem usar, o programa pede um novo login.
- Para sair, use o botão **Sair da conta**: ele apaga os dados do computador e revoga o acesso na Twitch. Você também pode remover o acesso a qualquer momento em [twitch.tv/settings/connections](https://www.twitch.tv/settings/connections).

## Problemas comuns

| Problema | O que fazer |
|---|---|
| Não consigo entrar | Confira se o navegador abriu a página da Twitch e se você clicou em **Ativar**. O código tem tempo limitado, então tente de novo se demorar. |
| "Login recusado" no log | Clique em **Sair da conta** e entre de novo. |
| Conectou, mas não envia nada | Ligue **Mostrar chat** e confira se o nome do bot e o canal estão certos. |
| Um evento não disparou nada | O bot pode ter mudado o texto da mensagem. Veja a linha `[chat]` no log e ajuste as palavras-chave no código. |
| Frota zarpou e não pescou | O log diz se o seu nick não apareceu na mensagem ou se o anti-spam segurou o envio. |
| Ignorou uma mensagem de torneio | O log mostra o texto ("Torneio: mensagem ignorada") para você conferir se era mesmo uma abertura. |
| Mochila cheia e nada vendeu | O log mostra em que etapa parou. Se não houver nada para vender, venda manualmente. |
| O antivírus apagou o `.exe` | É um falso positivo comum em programas feitos com PyInstaller. Adicione o arquivo às exceções. |
| Mensagem enviada, mas o jogo não respondeu | A Twitch descarta mensagens idênticas enviadas em menos de 30 segundos. Procure uma linha `TWITCH: ... NOTICE` no log. |

## Para quem quer rodar pelo código

Precisa de **Python 3.8 ou mais novo** (o Tkinter já vem junto). Não há dependências extras.

```
python pescar_gui.py
```

### Gerar o `.exe`

```
python -m pip install pyinstaller
python -m PyInstaller --onefile --noconsole --clean --name FishersFriend --icon icone.ico --add-data "icone.ico;." pescar_gui.py
```

O programa fica em `dist\FishersFriend.exe`.

### Ajustar as mensagens do bot

Se o bot mudar o texto de algum evento, as palavras-chave ficam no topo do `pescar_gui.py`, na seção **Palavras-chave**. Valores como o comando de venda, a lista de eventos que resetam o cooldown, a duração da expedição e a ordem de venda da mochila ficam na seção **Configuração**.

### Usar o seu próprio app da Twitch

Se você fizer um fork, registre um app em [dev.twitch.tv/console](https://dev.twitch.tv/console) com **Client Type: Public** e troque o `CLIENT_ID` no começo do arquivo. O Client ID não é secreto. Nunca coloque um token no código.

## Estrutura

```
pescar_gui.py   programa completo (interface, login e lógica)
icone.ico       ícone do programa
icone.png       imagem usada neste README
.gitignore      impede que config.json, dist/ e build/ subam por engano
```

## Avisos

- Este projeto é **independente** e não tem relação com a Twitch nem com o TwishGameBot.
- Automatizar comandos pode ser proibido nas regras de alguns canais ou jogos. **Confira com o dono do canal e dos mods antes de usar.** O uso é de sua responsabilidade e pode resultar em punições na sua conta.
- Você precisa ter permissão para falar no chat do canal (modo seguidores, inscritos, etc.).
