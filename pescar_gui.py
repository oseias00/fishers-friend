import json, os, queue, random, re, socket, sys, threading, time
import urllib.error, urllib.parse, urllib.request, webbrowser
import tkinter as tk
from tkinter import ttk, messagebox, font as tkfont

VARAS = {
    "Vara de bambu": 10, "Vara de madeira reforçada": 9, "Vara de fibra de vidro": 8,
    "Vara de aço": 7, "Vara de carbono": 6, "Vara encantada": 5,
    "Vara abissal": 4, "Vara lendária": 3, "Vara njord": 2,
}
ARQ = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~/.config"),
                   "FishersFriend", "config.json")

# ---------- Palavras-chave (ajuste aqui se o bot mudar o texto) ----------
MSG_PESCAR, MSG_EMBARCAR, MSG_ENTRAR, MSG_ACEITAR = "$pescar", "$embarcar", "$entrar", "$aceitar"
PALAVRAS_FROTA = ["lançou a frota", "digite $embarcar"]
PALAVRAS_ZARPOU, PALAVRAS_RESETADO = ["zarpou"], ["resetado"]
PALAVRAS_TURBO, PALAVRAS_TURBO_FIM = ["maré turbo"], ["acabou"]
PALAVRAS_VENDA, PALAVRAS_VENDA_FIM = ["venda turbinada pelos"], ["acabou", "terminou", "encerrou"]
PALAVRAS_MOCHILA = ["mochila", "cheia"]
PALAVRAS_TORNEIO = ["torneio"]
PALAVRAS_TORNEIO_IGNORAR = ["nenhum", "nenhuma", "não", "nao ", "inexist"]   # respostas tipo "nenhum torneio aberto"
PALAVRAS_TORNEIO_FIM = ["acabou", "terminou", "encerrou", "venceu", "vencedor", "ganhou", "campeão", "resultado"]
DURACAO_TURBO, FATOR_TURBO = 600, 0.5
PALAVRAS_EXPEDICAO_FIM = []   # opcional: palavras da msg que encerra a expedição (precisa te citar)
CD = {"frota": 120, "reset": 15, "turbo": 60, "venda": 120, "mochila": 60,
      "torneio": 120, "aceite": 30, "duelo": 15, "compra": 600}
PALAVRAS_DESCONTO = ["desconto na loja pelos"]
PALAVRAS_INVASAO = ["invasão pirata", "pesque", "afugentar"]   # "Invasão Pirata! Pesque Raro pra afugentar..."
# respostas do bot a um $vender sem nada daquela raridade
PALAVRAS_VENDA_VAZIA = ["quantidade inválida", "quantidade invalida",
                        "nenhum peixe pra vender", "nenhum peixe para vender"]
# Ordem em que a mochila cheia vende. Se uma etapa responder "quantidade inválida", passa pra próxima.
# Depois de comum > incomum > raro, tenta comum e incomum de novo; o último recurso é "todos".
ETAPAS_VENDA = ["comum", "incomum", "raro", "comum", "incomum", "todos"]
JANELA_VENDA = 40                             # s: tempo para o "quantidade inválida" valer como resposta à venda

# ---------- Login oficial da Twitch ----------
# Cole aqui o Client ID do seu app (dev.twitch.tv/console, tipo de cliente: Public)
CLIENT_ID = "ou5q0j7cdwzzrxdp4kp6ze63fq1il7"
ESCOPOS = "chat:read chat:edit"
URL_DEVICE = "https://id.twitch.tv/oauth2/device"
URL_TOKEN = "https://id.twitch.tv/oauth2/token"
URL_VALIDATE = "https://id.twitch.tv/oauth2/validate"
URL_REVOKE = "https://id.twitch.tv/oauth2/revoke"

# ---------- Configuração ----------
CFG = {
    "nick": "", "access_token": "", "refresh_token": "", "canal": "", "bot": "twishgamebot",
    "vara": "Vara abissal", "personalizado": False, "segundos": 240, "intervalo": 240,
    "debug": True,
    "comprar_desconto": False, "item_compra": "", "qtd_compra": "1",
    # valores fixos, só no código:
    "msg_vender": "$vender todos", "exp_seg": 1800,
    "eventos_reset": "sorte rara pelos, rede coletiva pelos, garrafa ao mar, concurso do menor peixe pelos, "
                     "peso pesado pelos, xp em dobro, cardume passageiro",
}
FUNCOES = {   # chave: (texto na interface, ligado por padrão)
    "pescar": ("Pescar auto", True),
    "frota": ("Frotas", True),
    "venda": ("Venda turbinada", True),
    "mochila": ("Mochila cheia", True),
    "torneio": ("Torneios", True),
    "duelo": ("Duelos", True),
}
# "reset" e "turbo" não são mais opções: ficam sempre ativos.
# Estão em FIXAS só para ignorar valores antigos que ainda existam no config.json salvo.
FIXAS = {"msg_vender", "eventos_reset", "exp_seg", "exp_min", "token", "lembrar_token", "intervalo",
         "reset", "turbo"}
for k, (_, on) in FUNCOES.items():
    CFG[k] = on

def salvar_cfg():
    try:
        os.makedirs(os.path.dirname(ARQ), exist_ok=True)
        with open(ARQ, "w", encoding="utf-8") as f:
            json.dump({k: v for k, v in CFG.items() if k not in FIXAS}, f, ensure_ascii=False, indent=2)
    except OSError:
        pass

def carregar_cfg():
    try:
        with open(ARQ, encoding="utf-8") as f:
            CFG.update({k: v for k, v in json.load(f).items() if k not in FIXAS})
    except (OSError, ValueError):
        pass

# ---------- Rede / autenticação ----------
def http(metodo, url, dados=None, headers=None):
    """Devolve (status, json). Status 0 = sem conexão."""
    corpo = urllib.parse.urlencode(dados).encode() if dados else None
    req = urllib.request.Request(url, data=corpo, method=metodo, headers=headers or {})
    if corpo:
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read().decode())
        except Exception: return e.code, {}
    except Exception:
        return 0, {}

def _guardar_tokens(j):
    CFG["access_token"] = j.get("access_token", "")
    CFG["refresh_token"] = j.get("refresh_token", CFG["refresh_token"])
    salvar_cfg()

def garantir_token():
    """True = token válido; False = precisa logar de novo; None = sem conexão no momento."""
    tok = CFG.get("access_token", "")
    if tok:
        st, j = http("GET", URL_VALIDATE, headers={"Authorization": f"OAuth {tok}"})
        if st == 200 and "chat:edit" in j.get("scopes", []):
            CFG["nick"] = j.get("login", CFG["nick"]); return True
        if st == 0 or st >= 500: return None
    rt = CFG.get("refresh_token", "")
    if rt:
        st, j = http("POST", URL_TOKEN, dados={"client_id": CLIENT_ID,
                     "grant_type": "refresh_token", "refresh_token": rt})
        if st == 200 and j.get("access_token"):
            _guardar_tokens(j); return garantir_token()
        if st == 0 or st >= 500: return None
    CFG["access_token"] = CFG["refresh_token"] = ""
    salvar_cfg()
    return False

class LoginThread(threading.Thread):
    """Login por código de dispositivo: a pessoa só autoriza no navegador."""
    def __init__(self, q):
        super().__init__(daemon=True)
        self.q, self.cancelar = q, threading.Event()

    def run(self):
        st, j = http("POST", URL_DEVICE, dados={"client_id": CLIENT_ID, "scopes": ESCOPOS})
        if st != 200 or "device_code" not in j:
            self.q.put(("login_erro", f"Não foi possível iniciar o login (erro {st}).\n"
                        "Confira o CLIENT_ID e se o app está como tipo Public.")); return
        self.q.put(("login_codigo", j["user_code"], j["verification_uri"]))
        fim = time.time() + j.get("expires_in", 1800)
        intervalo = j.get("interval", 5)
        while time.time() < fim and not self.cancelar.wait(intervalo):
            st, t = http("POST", URL_TOKEN, dados={
                "client_id": CLIENT_ID, "scopes": ESCOPOS, "device_code": j["device_code"],
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
            if st == 200 and t.get("access_token"):
                _guardar_tokens(t)
                if garantir_token():
                    self.q.put(("login_ok", CFG["nick"])); return
                self.q.put(("login_erro", "A Twitch não liberou as permissões de chat.")); return
            msg = str(t.get("message", "")).lower()
            if "pending" in msg: continue
            if "slow" in msg: intervalo += 5; continue
            self.q.put(("login_erro", f"Login não concluído: {t.get('message', st)}")); return
        if not self.cancelar.is_set():
            self.q.put(("login_erro", "O tempo para autorizar acabou. Tente de novo."))

# ---------- Detectores ----------
def eh_desconto(a, x):
    t = x.lower()
    return do_bot(a) and tudo(t, PALAVRAS_DESCONTO) and "acabou" not in t

def msg_compra():
    """Monta '$comprar item qtd' a partir do que foi digitado na interface (None se não houver item)."""
    item = re.sub(r"[\x00-\x1f\x7f]", "", str(CFG.get("item_compra", ""))).strip()[:60]
    if not item: return None
    try: qtd = max(1, min(999, int(str(CFG.get("qtd_compra", "1")).strip())))
    except ValueError: qtd = 1
    return f"$comprar {item} {qtd}"

def eh_invasao(a, x): return do_bot(a) and tudo(x.lower(), PALAVRAS_INVASAO)

def eh_qtd_invalida(a, x):
    t = x.lower()
    return do_bot(a) and algum(t, PALAVRAS_VENDA_VAZIA) and menciona_voce(t)

def menciona_voce(t):
    return re.search(rf"(?<![a-z0-9_]){re.escape(CFG['nick'].lower())}(?![a-z0-9_])", t) is not None

def do_bot(autor):
    return (not CFG["bot"].strip()) or autor == CFG["bot"].strip().lower()

def tudo(t, ps): return all(p in t for p in ps)
def algum(t, ps): return any(p in t for p in ps)

def eh_zarpou_voce(a, x):
    t = x.lower()
    return do_bot(a) and algum(t, PALAVRAS_ZARPOU) and menciona_voce(t)

def eh_fim_expedicao(a, x):
    t = x.lower()
    return bool(PALAVRAS_EXPEDICAO_FIM) and do_bot(a) and algum(t, PALAVRAS_EXPEDICAO_FIM) and menciona_voce(t)

def eh_frota(a, x): return do_bot(a) and tudo(x.lower(), PALAVRAS_FROTA)

def marca_outra_pessoa(t):
    """True se a mensagem marca (@) alguém que não seja você nem o bot."""
    eu, bot = CFG["nick"].lower(), CFG["bot"].strip().lower()
    return any(m not in (eu, bot) for m in re.findall(r"@([a-z0-9_]+)", t))

def eh_reset(a, x):
    if not do_bot(a): return False
    t = x.lower()
    if algum(t, PALAVRAS_ZARPOU): return menciona_voce(t)
    if algum(t, PALAVRAS_RESETADO):
        # reset de outra pessoa (ex.: doação) não vale pra mim; marcando só a mim, ou ninguém, vale
        return menciona_voce(t) or not marca_outra_pessoa(t)
    if "evento especial" in t and "acabou" not in t:
        eventos = [e.strip().lower() for e in CFG["eventos_reset"].split(",") if e.strip()]
        return algum(t, eventos)
    return False

def eh_turbo(a, x):
    t = x.lower()
    return do_bot(a) and tudo(t, PALAVRAS_TURBO) and not algum(t, PALAVRAS_TURBO_FIM)

def eh_fim_turbo(a, x):
    t = x.lower()
    return do_bot(a) and tudo(t, PALAVRAS_TURBO) and algum(t, PALAVRAS_TURBO_FIM)

def eh_venda(a, x):
    t = x.lower()
    return do_bot(a) and tudo(t, PALAVRAS_VENDA) and not algum(t, PALAVRAS_VENDA_FIM)

def eh_mochila(a, x):
    t = x.lower()
    return do_bot(a) and tudo(t, PALAVRAS_MOCHILA) and menciona_voce(t)

def eh_torneio(a, x):
    t = x.lower()
    return (a == CFG["bot"].strip().lower() and tudo(t, PALAVRAS_TORNEIO)
            and not algum(t, PALAVRAS_TORNEIO_FIM) and not algum(t, PALAVRAS_TORNEIO_IGNORAR))

def eh_desafio(a, x):
    t = x.lower()
    if not do_bot(a) or "desafiou" not in t or "$aceitar" not in t: return False
    return menciona_voce(t.split("desafiou", 1)[1].split("duelo", 1)[0])

def eh_duelo_ok(a, x):
    t = x.lower()
    return do_bot(a) and "duelo entre" in t and "confirmado" in t and menciona_voce(t)

def intervalo_atual(fim_turbo):
    base = CFG["intervalo"] * (FATOR_TURBO if time.time() < fim_turbo else 1)
    return base + random.randint(5, 30)

def parse_privmsg(linha):
    if " PRIVMSG " not in linha: return None, None
    try:
        return (linha.split("!", 1)[0].lstrip(":").lower(),
                linha.split(" PRIVMSG ", 1)[1].split(" :", 1)[1])
    except IndexError:
        return None, None

# ---------- Lógica ----------
def novo_estado():
    e = {k: 0 for k in CD}
    e.update(proximo_pescar=time.time() + 5, fim_turbo=0, expedicao_ate=0, venda_pendente=0,
             venda_nivel=0, venda_t=0, pescar_apos=0)
    return e

def vender_nivel(est, env, nivel):
    """Vende por raridade ($vender comum/incomum/raro/todos) e agenda o $pescar ~2s depois."""
    env(f"$vender {ETAPAS_VENDA[nivel]}")
    est["venda_nivel"], est["venda_t"] = nivel, time.time()
    est["pescar_apos"] = time.time() + random.uniform(1.5, 2.5)
    est["proximo_pescar"] = max(est["proximo_pescar"], est["pescar_apos"] + 30)   # o timer não atravessa

def tratar(est, autor, texto, env, esperar, log):
    if autor == CFG["nick"].lower(): return
    agora = time.time()
    ok = lambda k: agora - est[k] >= CD[k]
    def agendar(): est["proximo_pescar"] = time.time() + intervalo_atual(est["fim_turbo"])
    def d(a, b): esperar(random.uniform(a, b))

    # Diagnóstico: zarpou que não te cita
    if do_bot(autor) and algum(texto.lower(), PALAVRAS_ZARPOU) and not menciona_voce(texto.lower()):
        log(f"Zarpou ignorado: não achei '{CFG['nick']}' na mensagem.")

    # Diagnóstico: mensagem de torneio que não foi tratada como abertura
    if (autor == CFG["bot"].strip().lower() and tudo(texto.lower(), PALAVRAS_TORNEIO)
            and not eh_torneio(autor, texto)):
        log("Torneio: mensagem ignorada (não parece abertura): " + texto[:90])

    # Expedição: o turbo não vale para quem está nela
    if eh_zarpou_voce(autor, texto):
        est["expedicao_ate"] = agora + CFG["exp_seg"]
        if est["fim_turbo"] > agora: log("Expedição iniciada: maré turbo anulada.")
        est["fim_turbo"] = 0
    elif eh_fim_expedicao(autor, texto):
        est["expedicao_ate"] = 0
        log("Expedição encerrada.")
    em_expedicao = agora < est["expedicao_ate"]

    if eh_fim_turbo(autor, texto):
        est["fim_turbo"] = 0
    elif eh_qtd_invalida(autor, texto):
        # resposta do bot a um $vender sem nada daquela raridade: sobe para a próxima
        if est["venda_t"] and agora - est["venda_t"] <= JANELA_VENDA:
            nivel = est["venda_nivel"] + 1
            if nivel < len(ETAPAS_VENDA):
                if ETAPAS_VENDA[nivel] == "todos":
                    log("Sem comuns, incomuns nem raros pra vender: usando '$vender todos' como último recurso.")
                else:
                    log(f"Nada '{ETAPAS_VENDA[nivel - 1]}' pra vender. Tentando '{ETAPAS_VENDA[nivel]}'...")
                d(1, 2.5); vender_nivel(est, env, nivel)
            else:
                log("Mochila cheia e nada pôde ser vendido, nem com '$vender todos'. Confira se os peixes não estão protegidos no site.")
                est["venda_t"] = est["pescar_apos"] = 0
                est["mochila"] = time.time() + 540   # espera ~10 min antes de tentar de novo
    elif CFG["mochila"] and eh_mochila(autor, texto):
        if ok("mochila"):
            log("Mochila cheia! Vendendo os peixes comuns...")
            d(1.5, 4); vender_nivel(est, env, 0)
            est["mochila"] = time.time()
    elif CFG["duelo"] and eh_desafio(autor, texto):
        if ok("aceite"):
            log("Desafio de duelo! Aceitando...")
            d(1, 2.5); env(MSG_ACEITAR); est["aceite"] = time.time()
    elif eh_duelo_ok(autor, texto):   # sempre pesca ao confirmar, aceito manual ou automático
        if ok("duelo"):
            log("Duelo confirmado! Pescando...")
            d(1, 2.5); env(MSG_PESCAR); est["duelo"] = est["reset"] = time.time(); agendar()
    elif CFG["torneio"] and eh_torneio(autor, texto):
        if em_expedicao:
            log("Torneio aberto, mas você está em expedição: não vou entrar.")
        elif ok("torneio"):
            log("Torneio aberto! Entrando...")
            d(1.5, 4); env(MSG_ENTRAR); d(2.5, 4); env(MSG_PESCAR)
            est["torneio"] = time.time(); agendar()
    elif CFG["venda"] and eh_venda(autor, texto):
        if ok("venda"):
            # agenda a venda (sem travar o programa): sai num momento aleatório de até 4 min
            espera = random.uniform(1.5, 240)
            est["venda_pendente"] = time.time() + espera
            est["venda"] = time.time()
            log(f"Venda turbinada! Vou vender daqui a {int(espera)}s.")
    elif eh_turbo(autor, texto):
        if ok("turbo"):
            est["turbo"] = time.time()
            if em_expedicao:
                # em expedição o turbo não reduz o cooldown, mas o reset da pesca vale
                log("Maré turbo em expedição: sem cooldown reduzido, mas o cooldown foi resetado. Pescando...")
                est["fim_turbo"] = 0
            else:
                log("Maré turbo! Cooldown pela metade por 10 min.")
                est["fim_turbo"] = time.time() + DURACAO_TURBO
            d(1.5, 4); env(MSG_PESCAR); est["reset"] = time.time(); agendar()
    elif CFG["comprar_desconto"] and eh_desconto(autor, texto):
        if ok("compra"):
            cmd = msg_compra()
            est["compra"] = time.time()
            if cmd:
                log(f"Desconto na loja! Comprando: {cmd}")
                d(1, 10); env(cmd)
            else:
                log("Desconto na loja, mas nenhum item foi definido no cartão 'Compra no desconto'.")
    elif eh_invasao(autor, texto):
        if ok("reset"):
            m = re.search(r"pesque\s+([^\s!?.,]+)", texto.lower())
            log(f"Invasão pirata! Pesque {m.group(1) if m else '?'} pra afugentar. Pescando...")
            d(1, 10); env(MSG_PESCAR); est["reset"] = time.time(); agendar()
    elif eh_frota(autor, texto):
        if em_expedicao:
            log("Frota aberta, mas você já está em expedição: não vou embarcar.")
        elif CFG["frota"] and ok("frota"):
            log("Frota aberta! Embarcando...")
            d(1, 30); env(MSG_EMBARCAR); est["frota"] = time.time()
    elif eh_reset(autor, texto):
        if ok("reset"):
            log("Cooldown resetado! Pescando...")
            d(1, 10); env(MSG_PESCAR); est["reset"] = time.time(); agendar()
        else:
            log("Reset ignorado: outro $pescar de reset saiu há menos de 15s.")

def pendentes(est, env):
    """Envia o que ficou agendado (venda turbinada) quando chega a hora."""
    if est["venda_pendente"] and time.time() >= est["venda_pendente"]:
        est["venda_pendente"] = 0
        env(CFG["msg_vender"])
        est["venda"] = time.time()
    if est["pescar_apos"] and time.time() >= est["pescar_apos"]:   # $pescar depois de vender por raridade
        est["pescar_apos"] = 0
        env(MSG_PESCAR)
        est["proximo_pescar"] = time.time() + intervalo_atual(est["fim_turbo"])

class Bot(threading.Thread):
    def __init__(self, log):
        super().__init__(daemon=True)
        self.log, self.parar, self.s, self.est = log, threading.Event(), None, None

    def conectar(self):
        s = socket.socket(); s.settimeout(15)
        s.connect(("irc.chat.twitch.tv", 6667))
        s.send(f"PASS oauth:{CFG['access_token']}\r\nNICK {CFG['nick'].lower()}\r\n"
               f"JOIN #{CFG['canal'].lower()}\r\n".encode())
        s.settimeout(1)
        return s

    def env(self, texto):
        self.s.send(f"PRIVMSG #{CFG['canal'].lower()} :{texto}\r\n".encode("utf-8"))
        self.log(f"{time.strftime('%H:%M:%S')} enviado: {texto}")

    def run(self):
        r = garantir_token()
        if r is False:
            self.log("Sessão expirada: entre com a Twitch novamente."); return
        if r is None:
            self.log("Sem conexão com a Twitch. Tente de novo."); return
        est, buf = novo_estado(), b""
        self.est = est
        try:
            self.s = self.conectar()
        except OSError as e:
            self.log(f"Falha ao conectar: {e}"); return
        while not self.parar.is_set():
            try:
                try:
                    dados = self.s.recv(4096)
                    if not dados: raise ConnectionError("fechada")
                    buf += dados
                except socket.timeout:
                    pass
                while b"\r\n" in buf and not self.parar.is_set():
                    bruta, buf = buf.split(b"\r\n", 1)
                    linha = bruta.decode("utf-8", errors="replace")
                    if linha.startswith("PING"):
                        self.s.send(b"PONG :tmi.twitch.tv\r\n"); continue
                    autor, texto = parse_privmsg(linha)
                    if texto is None:
                        low = linha.lower()
                        if "authentication failed" in low or "login unsuccessful" in low:
                            self.log("Login recusado pelo chat. Saia da conta e entre de novo.")
                            self.parar.set(); break
                        if " 001 " in linha: self.log("Conectado ao chat!")
                        elif "NOTICE" in linha: self.log("TWITCH: " + linha)
                        continue
                    if CFG["debug"]: self.log(f"[chat] {autor}: {texto}")
                    try:
                        tratar(est, autor, texto, self.env, self.parar.wait, self.log)
                    except (ConnectionError, OSError):
                        raise
                    except Exception as e:
                        self.log(f"Falha interna ao tratar a mensagem: {e!r}")
                pendentes(est, self.env)
                if CFG["pescar"] and time.time() >= est["proximo_pescar"]:
                    self.env(MSG_PESCAR)
                    est["proximo_pescar"] = time.time() + intervalo_atual(est["fim_turbo"])
            except (ConnectionError, OSError):
                if self.parar.is_set(): break
                self.log("Conexão caiu, reconectando...")
                while not self.parar.wait(10):
                    r = garantir_token()   # renova o token se já passou das ~4h
                    if r is False:
                        self.log("Sessão expirada: entre com a Twitch novamente.")
                        self.parar.set(); break
                    if r is None:
                        self.log("Sem conexão com a Twitch, tentando de novo..."); continue
                    try: self.s = self.conectar(); buf = b""; break
                    except OSError: self.log("Falhou, tentando de novo...")
        try: self.s.close()
        except Exception: pass
        self.log("Desconectado.")


# ---------- Interface ----------
BG, PAINEL, CAMPO, BORDA, LOGBG = "#0e1116", "#151a22", "#1e2530", "#283140", "#090c10"
TXT, SUB = "#e8ebf0", "#8c96a6"
ACENTO, ACENTO2, OURO, TXT_ACENTO = "#ff9f1c", "#e08600", "#ffd166", "#1b1305"   # cores do ícone
VERDE, VERMELHO, DESAB = "#3ddc84", "#ff6b6b", "#566070"
FONTE, MONO = "Segoe UI", "Consolas"
LARGURA_LARGA, LARGURA_SUB, LARGURA_PILL = 820, 640, 560   # abaixo disso: empilha / esconde subtítulo / esconde o estado

ICONE_64 = (
    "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"
)
ICONE_32 = (
    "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"
)

def escolher_fontes(root):
    fam = set(tkfont.families(root))
    f = next((n for n in ("Segoe UI", "Inter", "SF Pro Text", "Helvetica Neue", "Noto Sans", "DejaVu Sans") if n in fam), "TkDefaultFont")
    m = next((n for n in ("Cascadia Mono", "Consolas", "SF Mono", "Menlo", "DejaVu Sans Mono") if n in fam), "TkFixedFont")
    return f, m

class Botao(tk.Canvas):
    """Botão arredondado com hover. Aceita config(text=, state=, estilo=, command=)."""
    ESTILOS = {   # normal, hover, texto
        "primario": (ACENTO, ACENTO2, TXT_ACENTO),
        "neutro": ("#252d3a", "#313b4c", TXT),
    }

    def __init__(self, pai, texto, comando, estilo="neutro", altura=38, largura=10, fundo=PAINEL, tam=10):
        super().__init__(pai, height=altura, width=largura, bg=fundo, highlightthickness=0, bd=0)
        self.texto, self.comando, self.estilo, self.estado, self.tam = texto, comando, estilo, "normal", tam
        self.passou = self.premido = False
        self.bind("<Configure>", lambda e: self.desenhar())
        self.bind("<Enter>", lambda e: self._hover(True))
        self.bind("<Leave>", lambda e: self._hover(False))
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<ButtonRelease-1>", self._release)
        self._cursor()

    def configure(self, cnf=None, **kw):
        mudou = False
        for chave, attr in (("text", "texto"), ("state", "estado"), ("estilo", "estilo"), ("command", "comando")):
            if chave in kw:
                novo = kw.pop(chave)
                if getattr(self, attr) != novo:
                    setattr(self, attr, novo); mudou = True
        if cnf or kw:
            super().configure(cnf, **kw)
        if mudou:
            self._cursor(); self.desenhar()
    config = configure

    def _cursor(self):
        super().configure(cursor="arrow" if self.estado == "disabled" else "hand2")

    def _hover(self, v):
        self.passou = v; self.desenhar()

    def _press(self, e):
        if self.estado != "disabled":
            self.premido = True; self.desenhar()

    def _release(self, e):
        era, self.premido = self.premido, False
        self.desenhar()
        if era and self.estado != "disabled" and self.comando \
                and 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height():
            self.comando()

    def _rr(self, x1, y1, x2, y2, r, **kw):
        r = max(1, min(r, (y2 - y1) // 2))
        pts = [x1 + r, y1, x1 + r, y1, x2 - r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y1 + r, x2, y2 - r,
               x2, y2 - r, x2, y2, x2 - r, y2, x2 - r, y2, x1 + r, y2, x1 + r, y2, x1, y2, x1, y2 - r,
               x1, y2 - r, x1, y1 + r, x1, y1 + r, x1, y1]
        return self.create_polygon(pts, smooth=True, **kw)

    def desenhar(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4 or h < 4: return
        normal, hover, fg = self.ESTILOS.get(self.estilo, self.ESTILOS["neutro"])
        if self.estado == "disabled": cor, fg = "#1a2029", DESAB
        elif self.premido or self.passou: cor = hover
        else: cor = normal
        self._rr(1, 1, w - 1, h - 1, 10, fill=cor, outline=cor)
        self.create_text(w // 2, h // 2, text=self.texto, fill=fg, font=(FONTE, self.tam, "bold"))

class Chave(tk.Canvas):
    """Interruptor (liga/desliga) ligado a uma BooleanVar."""
    def __init__(self, pai, var, fundo=PAINEL):
        super().__init__(pai, width=42, height=24, bg=fundo, highlightthickness=0, bd=0, cursor="hand2")
        self.var = var
        var.trace_add("write", lambda *a: self.desenhar())
        self.bind("<Button-1>", lambda e: self.alternar())
        self.desenhar()

    def alternar(self):
        self.var.set(not self.var.get())

    def desenhar(self):
        try:
            self.delete("all")
            on = bool(self.var.get())
            cor = ACENTO if on else "#334055"
            self.create_oval(1, 1, 23, 23, fill=cor, outline=cor)
            self.create_oval(19, 1, 41, 23, fill=cor, outline=cor)
            self.create_rectangle(12, 1, 30, 23, fill=cor, outline=cor)
            x = 21 if on else 3
            self.create_oval(x, 3, x + 18, 21, fill="#ffffff", outline="#ffffff")
        except tk.TclError:
            pass

class Rolavel(tk.Frame):
    """Área com rolagem vertical que estica o conteúdo quando a janela é maior que ele."""
    def __init__(self, pai, bg):
        super().__init__(pai, bg=bg)
        self.cv = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.sb = ttk.Scrollbar(self, orient="vertical", command=self.cv.yview)
        self.cv.configure(yscrollcommand=self.sb.set)
        self.sb.pack(side="right", fill="y")
        self.cv.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.cv, bg=bg)
        self.win = self.cv.create_window(0, 0, window=self.inner, anchor="nw")
        self.cv.bind("<Configure>", lambda e: self.ajustar())
        self.inner.bind("<Configure>", lambda e: self.ajustar())
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.bind_all(ev, self.rolar, add="+")

    def ajustar(self):
        w, h = self.cv.winfo_width(), self.cv.winfo_height()
        alvo = max(h, self.inner.winfo_reqheight())
        self.cv.itemconfigure(self.win, width=w, height=alvo)
        self.cv.configure(scrollregion=(0, 0, w, alvo))
        if alvo <= h: self.cv.yview_moveto(0)

    def rolar(self, e):
        if isinstance(e.widget, (tk.Text, tk.Listbox)): return
        if self.inner.winfo_reqheight() <= self.cv.winfo_height(): return
        if e.num == 4: n = -1
        elif e.num == 5: n = 1
        else: n = -1 if e.delta > 0 else 1
        self.cv.yview_scroll(n * 2, "units")

class App(tk.Tk):
    def __init__(self):
        global FONTE, MONO
        if sys.platform == "win32":   # faz o ícone próprio aparecer na barra de tarefas
            try:
                import ctypes
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ultrax.fishersfriend")
            except Exception:
                pass
        super().__init__()
        FONTE, MONO = escolher_fontes(self)
        self.title("fisher's friend by ultrax"); self.geometry("1020x720"); self.minsize(360, 480)
        self.q, self.bot, self.v, self.login_t, self.dlg = queue.Queue(), None, {}, None, None
        self.largo, self.sub_vis, self.pill_vis = True, True, True
        self.ico64, self.ico32 = tk.PhotoImage(data=ICONE_64), tk.PhotoImage(data=ICONE_32)
        try: self.iconphoto(True, self.ico64)
        except tk.TclError: pass
        carregar_cfg()
        self.estilos(); self.montar(); self.sync()
        self.bind("<Configure>", self.ao_redimensionar)
        self.protocol("WM_DELETE_WINDOW", self.fechar)
        self.after(100, self.drenar)

    # ----- estilos -----
    def estilos(self):
        self.configure(bg=BG)
        st = ttk.Style(self); st.theme_use("clam")
        st.configure(".", background=BG, foreground=TXT, fieldbackground=CAMPO, font=(FONTE, 10),
                     bordercolor=BORDA, troughcolor=BG)
        borda = dict(bordercolor=BORDA, lightcolor=BORDA, darkcolor=BORDA)
        foco = dict(bordercolor=[("focus", ACENTO)], lightcolor=[("focus", ACENTO)], darkcolor=[("focus", ACENTO)])
        st.configure("TEntry", fieldbackground=CAMPO, foreground=TXT, insertcolor=TXT, padding=(8, 6), **borda)
        st.map("TEntry", fieldbackground=[("disabled", PAINEL)], foreground=[("disabled", DESAB)], **foco)
        st.configure("TCombobox", fieldbackground=CAMPO, background=CAMPO, foreground=TXT,
                     arrowcolor=SUB, padding=(8, 6), **borda)
        st.map("TCombobox", fieldbackground=[("readonly", CAMPO), ("disabled", PAINEL)],
               foreground=[("readonly", TXT), ("disabled", DESAB)],
               background=[("active", "#283140"), ("disabled", PAINEL)],
               arrowcolor=[("disabled", DESAB)],
               selectbackground=[("readonly", CAMPO)], selectforeground=[("readonly", TXT)], **foco)
        self.option_add("*TCombobox*Listbox.background", CAMPO)
        self.option_add("*TCombobox*Listbox.foreground", TXT)
        self.option_add("*TCombobox*Listbox.selectBackground", ACENTO)
        self.option_add("*TCombobox*Listbox.selectForeground", TXT_ACENTO)
        self.bind_class("TCombobox", "<MouseWheel>", lambda e: None)   # evita trocar a vara rolando a página
        for nome, trilho in (("Vertical.TScrollbar", BG), ("Log.Vertical.TScrollbar", LOGBG)):
            st.configure(nome, background="#2f3846", troughcolor=trilho, bordercolor=trilho,
                         lightcolor="#2f3846", darkcolor="#2f3846", arrowcolor=SUB, relief="flat")
            st.map(nome, background=[("active", "#445064"), ("pressed", "#445064")])
            try:   # barra fina, sem setinhas
                st.layout(nome, [("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
                    ("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})]})])
            except tk.TclError:
                pass

    def var(self, chave, tipo=tk.StringVar):
        self.v[chave] = tipo(value=CFG[chave])
        self.v[chave].trace_add("write", lambda *a: self.sync())
        return self.v[chave]

    # ----- peças -----
    def card(self, pai, titulo, pady=(0, 10)):
        f = tk.Frame(pai, bg=PAINEL, highlightthickness=1, highlightbackground=BORDA, highlightcolor=BORDA)
        f.pack(fill="x", pady=pady)
        tk.Label(f, text=titulo.upper(), bg=PAINEL, fg=SUB, font=(FONTE, 8, "bold")).pack(anchor="w", padx=12, pady=(10, 5))
        c = tk.Frame(f, bg=PAINEL); c.pack(fill="x", padx=12, pady=(0, 12))
        return c

    def linha_chave(self, pai, texto, var, pady=4):
        f = tk.Frame(pai, bg=PAINEL); f.pack(fill="x", pady=pady)
        ch = Chave(f, var); ch.pack(side="right")
        lab = tk.Label(f, text=texto, bg=PAINEL, fg=TXT, font=(FONTE, 10), anchor="w", cursor="hand2")
        lab.pack(side="left", fill="x", expand=True)
        lab.bind("<Button-1>", lambda e: ch.alternar())
        return f

    def montar(self):
        # Cabeçalho: marca, estado da conexão e o botão principal (sempre visível, sem rolar)
        topo = tk.Frame(self, bg=PAINEL); topo.pack(fill="x")
        tk.Label(topo, image=self.ico32, bg=PAINEL).pack(side="left", padx=(14, 10), pady=10)
        tit = tk.Frame(topo, bg=PAINEL); tit.pack(side="left")
        tk.Label(tit, text="fisher's friend", bg=PAINEL, fg=TXT, font=(FONTE, 14, "bold")).pack(anchor="w")
        self.lbl_sub = tk.Label(tit, text="o seu amigo auxiliar de pesca  ·  by ultrax", bg=PAINEL, fg=SUB,
                                font=(FONTE, 9))
        self.lbl_sub.pack(anchor="w")
        self.btn_run = Botao(topo, "▶  Conectar", self.conectar, "primario", altura=34, largura=134, fundo=PAINEL)
        self.btn_run.pack(side="right", padx=(10, 14))
        self.pill = tk.Frame(topo, bg=CAMPO); self.pill.pack(side="right")
        self.dot = tk.Label(self.pill, text="●", bg=CAMPO, fg=SUB, font=(FONTE, 10)); self.dot.pack(side="left", padx=(10, 4), pady=5)
        self.status = tk.Label(self.pill, text="Desconectado", bg=CAMPO, fg=TXT, font=(FONTE, 9, "bold"))
        self.status.pack(side="left", padx=(0, 12))
        tk.Frame(self, bg=ACENTO, height=2).pack(fill="x")

        # Corpo rolável (duas colunas em janela larga, empilhado em janela pequena)
        self.rol = Rolavel(self, BG); self.rol.pack(fill="both", expand=True)
        self.corpo = self.rol.inner
        self.esq, self.dir = tk.Frame(self.corpo, bg=BG), tk.Frame(self.corpo, bg=BG)
        esq, dir_ = self.esq, self.dir

        # Conexão: conta + canal + bot
        c = self.card(esq, "Conexão")
        self.lbl_conta = tk.Label(c, text="", bg=PAINEL, fg=SUB, font=(FONTE, 10), anchor="w", justify="left")
        self.lbl_conta.pack(fill="x")
        self.btn_conta = Botao(c, "Entrar com a Twitch", self.conta_click, "primario", altura=34)
        self.btn_conta.pack(fill="x", pady=(8, 0))
        r = tk.Frame(c, bg=PAINEL); r.pack(fill="x", pady=(12, 0)); r.columnconfigure((0, 1), weight=1, uniform="cb")
        self.campos = []
        for i, (rot, ch) in enumerate((("Canal", "canal"), ("Bot do canal", "bot"))):
            f = tk.Frame(r, bg=PAINEL); f.grid(row=0, column=i, sticky="ew", padx=(0, 6) if i == 0 else (6, 0))
            tk.Label(f, text=rot, bg=PAINEL, fg=SUB, font=(FONTE, 9), anchor="w").pack(fill="x", pady=(0, 3))
            e = ttk.Entry(f, textvariable=self.var(ch)); e.pack(fill="x")
            self.campos.append(e)

        # Vara
        c = self.card(esq, "Vara")
        self.cb = ttk.Combobox(c, textvariable=self.var("vara"), values=list(VARAS), state="readonly")
        self.cb.pack(fill="x")
        g = tk.Frame(c, bg=PAINEL); g.pack(fill="x", pady=(8, 0))
        Chave(g, self.var("personalizado", tk.BooleanVar)).pack(side="right")
        self.ent_seg = ttk.Entry(g, textvariable=self.var("segundos"), width=6, justify="center")
        self.ent_seg.pack(side="right", padx=(0, 8))
        tk.Label(g, text="Tempo personalizado (s)", bg=PAINEL, fg=TXT, font=(FONTE, 9)).pack(side="left")
        self.lbl_cd = tk.Label(c, text="", bg=PAINEL, fg=SUB, font=(FONTE, 8), anchor="w", justify="left")
        self.lbl_cd.pack(fill="x", pady=(6, 0))

        # Funções (duas colunas)
        c = self.card(esq, "Funções")
        g = tk.Frame(c, bg=PAINEL); g.pack(fill="x"); g.columnconfigure((0, 1), weight=1, uniform="fn")
        for i, (k, (txt, _)) in enumerate(FUNCOES.items()):
            cel = tk.Frame(g, bg=PAINEL)
            cel.grid(row=i // 2, column=i % 2, sticky="ew", pady=4, padx=(0, 8) if i % 2 == 0 else (8, 0))
            ch = Chave(cel, self.var(k, tk.BooleanVar)); ch.pack(side="left")
            lab = tk.Label(cel, text=txt, bg=PAINEL, fg=TXT, font=(FONTE, 9), anchor="w", cursor="hand2")
            lab.pack(side="left", padx=(8, 0))
            lab.bind("<Button-1>", lambda e, ch=ch: ch.alternar())
        tk.Label(c, text="Maré turbo e resets de cooldown ficam sempre ativos.", bg=PAINEL, fg=SUB,
                 font=(FONTE, 8), anchor="w", justify="left").pack(fill="x", pady=(6, 0))

        # Compra no desconto
        c = self.card(esq, "Compra no desconto da loja", pady=(0, 0))
        self.linha_chave(c, "Comprar quando houver desconto", self.var("comprar_desconto", tk.BooleanVar), pady=(0, 6))
        tk.Label(c, text="Item (nome ou id) e quantidade", bg=PAINEL, fg=SUB, font=(FONTE, 9), anchor="w").pack(fill="x", pady=(0, 3))
        g = tk.Frame(c, bg=PAINEL); g.pack(fill="x")
        Botao(g, "+", lambda: self.ajustar_qtd(1), "neutro", altura=30, largura=32, fundo=PAINEL, tam=11).pack(side="right")
        ttk.Entry(g, textvariable=self.var("qtd_compra"), width=4, justify="center").pack(side="right", padx=5)
        Botao(g, "−", lambda: self.ajustar_qtd(-1), "neutro", altura=30, largura=32, fundo=PAINEL, tam=11).pack(side="right")
        ttk.Entry(g, textvariable=self.var("item_compra")).pack(side="left", fill="x", expand=True, padx=(0, 8))

        # Status ao vivo
        c = self.card(dir_, "Agora")
        self.grade = tk.Frame(c, bg=PAINEL); self.grade.pack(fill="x")
        self.tiles, self.cols = {}, 0
        for k, rot in (("pescar", "Próximo $pescar"), ("turbo", "Maré turbo"),
                       ("exped", "Expedição"), ("venda", "Venda agendada")):
            f = tk.Frame(self.grade, bg=CAMPO)
            tk.Label(f, text=rot.upper(), bg=CAMPO, fg=SUB, font=(FONTE, 7, "bold")).pack(anchor="w", padx=10, pady=(8, 0))
            v = tk.Label(f, text="—", bg=CAMPO, fg=SUB, font=(FONTE, 14, "bold")); v.pack(anchor="w", padx=10, pady=(0, 8))
            self.tiles[k] = (f, v)

        # Log
        top = tk.Frame(dir_, bg=BG); top.pack(fill="x", pady=(0, 8))
        tk.Label(top, text="Atividade", bg=BG, fg=TXT, font=(FONTE, 12, "bold")).pack(side="left")
        Botao(top, "Limpar", self.limpar_log, "neutro", altura=28, largura=64, fundo=BG, tam=9).pack(side="right")
        sw = tk.Frame(top, bg=BG); sw.pack(side="right", padx=(0, 12))
        tk.Label(sw, text="Mostrar chat", bg=BG, fg=SUB, font=(FONTE, 9)).pack(side="left", padx=(0, 8))
        Chave(sw, self.var("debug", tk.BooleanVar), fundo=BG).pack(side="left")
        caixa = tk.Frame(dir_, bg=LOGBG, highlightthickness=1, highlightbackground=BORDA, highlightcolor=BORDA)
        caixa.pack(fill="both", expand=True)
        self.log_w = tk.Text(caixa, bg=LOGBG, fg=TXT, relief="flat", wrap="word", font=(MONO, 10), height=12,
                             padx=12, pady=10, insertbackground=TXT, highlightthickness=0, borderwidth=0)
        sb = ttk.Scrollbar(caixa, style="Log.Vertical.TScrollbar", command=self.log_w.yview)
        self.log_w.config(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); self.log_w.pack(fill="both", expand=True)
        for tag, cor in (("env", VERDE), ("chat", "#6f7a8a"), ("erro", VERMELHO), ("info", OURO)):
            self.log_w.tag_config(tag, foreground=cor)

        self.regrade(4)
        self.arranjar()

    # ----- responsividade -----
    def arranjar(self):
        c = self.corpo
        for w in (self.esq, self.dir): w.grid_forget()
        for i in range(2):
            c.columnconfigure(i, weight=0, minsize=0); c.rowconfigure(i, weight=0, minsize=0)
        if self.largo:   # lado a lado
            c.columnconfigure(0, weight=0, minsize=360); c.columnconfigure(1, weight=1); c.rowconfigure(0, weight=1)
            self.esq.grid(row=0, column=0, sticky="nsew", padx=(14, 7), pady=14)
            self.dir.grid(row=0, column=1, sticky="nsew", padx=(7, 14), pady=14)
        else:            # empilhado (janela pequena)
            c.columnconfigure(0, weight=1); c.rowconfigure(1, weight=1)
            self.esq.grid(row=0, column=0, sticky="nsew", padx=14, pady=(14, 7))
            self.dir.grid(row=1, column=0, sticky="nsew", padx=14, pady=(7, 14))
        self.rol.ajustar()

    def regrade(self, cols):
        """Distribui os quadrinhos de status: 4 em linha em janela larga, 2x2 nas demais."""
        if cols == self.cols: return
        self.cols = cols
        for f, _ in self.tiles.values(): f.grid_forget()
        for i in range(4): self.grade.columnconfigure(i, weight=1 if i < cols else 0, uniform="t" if i < cols else "")
        for n, (f, _) in enumerate(self.tiles.values()):
            f.grid(row=n // cols, column=n % cols, sticky="ew", padx=3, pady=3)

    def ao_redimensionar(self, e):
        if e.widget is not self: return
        largo = e.width >= LARGURA_LARGA
        if largo != self.largo:
            self.largo = largo; self.arranjar()
        self.regrade(4 if e.width >= 980 else 2)
        sub = e.width >= LARGURA_SUB
        if sub != self.sub_vis:
            self.sub_vis = sub
            if sub: self.lbl_sub.pack(anchor="w")
            else: self.lbl_sub.pack_forget()
        pill = e.width >= LARGURA_PILL
        if pill != self.pill_vis:
            self.pill_vis = pill
            if pill: self.pill.pack(side="right")   # empacotado depois do botão: fica à esquerda dele
            else: self.pill.pack_forget()

    def ajustar_qtd(self, delta):
        try: n = int(str(self.v["qtd_compra"].get()).strip())
        except ValueError: n = 1
        self.v["qtd_compra"].set(str(max(1, min(999, n + delta))))

    def sync(self):
        for k, var in self.v.items():
            try: CFG[k] = var.get()
            except tk.TclError: pass
        try: seg = int(str(CFG["segundos"]).strip())
        except ValueError: seg = 0
        CFG["intervalo"] = seg if (CFG["personalizado"] and seg > 0) else VARAS.get(CFG["vara"], 4) * 60
        if hasattr(self, "lbl_cd"):
            m, s = divmod(CFG["intervalo"], 60)
            self.lbl_cd.config(text=f"Cooldown usado: {m}m{s:02d}s  ·  turbo: metade")
            pers = bool(CFG["personalizado"])
            self.cb.config(state="disabled" if pers else "readonly")
            self.ent_seg.config(state="normal" if pers else "disabled")

    # ----- log -----
    def logar(self, msg): self.q.put(msg)

    def limpar_log(self): self.log_w.delete("1.0", "end")

    def escrever(self, msg):
        low = msg.lower()
        tag = ("env" if "enviado:" in msg else "chat" if msg.startswith("[chat]") else
               "erro" if any(p in low for p in ("recusado", "falha", "falhou", "caiu", "expirada", "sem conexão"))
               else "info")
        if not re.match(r"\d\d:\d\d:\d\d", msg):
            msg = f"{time.strftime('%H:%M:%S')}  {msg}"
        self.log_w.insert("end", msg + "\n", tag); self.log_w.see("end")
        if int(self.log_w.index("end-1c").split(".")[0]) > 1500: self.log_w.delete("1.0", "300.0")

    # ----- conta -----
    def logado(self): return bool(CFG["refresh_token"] or CFG["access_token"])

    def conta_click(self):
        if self.logado():
            if not messagebox.askyesno("Sair da conta", "Sair da conta da Twitch neste computador?"): return
            tok = CFG["access_token"]
            if tok and CLIENT_ID and not CLIENT_ID.startswith("COLE"):
                threading.Thread(target=http, args=("POST", URL_REVOKE),
                                 kwargs={"dados": {"client_id": CLIENT_ID, "token": tok}}, daemon=True).start()
            CFG["access_token"] = CFG["refresh_token"] = CFG["nick"] = ""; salvar_cfg()
            self.logar("Você saiu da conta.")
        else:
            if not CLIENT_ID or CLIENT_ID.startswith("COLE"):
                messagebox.showinfo("Falta configurar", "O CLIENT_ID do app ainda não foi colocado no código.\n"
                                    "Veja o passo a passo no README e cole o Client ID no topo do arquivo."); return
            self.login_t = LoginThread(self.q); self.login_t.start()

    def dialogo_login(self, codigo, url):
        webbrowser.open(url)
        d = self.dlg = tk.Toplevel(self); d.title("Entrar com a Twitch"); d.configure(bg=PAINEL)
        d.resizable(False, False); d.transient(self)
        try: d.iconphoto(False, self.ico64)
        except tk.TclError: pass
        tk.Frame(d, bg=ACENTO, height=3).pack(fill="x")
        corpo = tk.Frame(d, bg=PAINEL); corpo.pack(padx=28, pady=22)
        tk.Label(corpo, text="Autorize no navegador", bg=PAINEL, fg=TXT, font=(FONTE, 14, "bold")).pack()
        tk.Label(corpo, text="Abrimos a página da Twitch. Entre na sua conta e clique em Ativar.\n"
                             "Se ela pedir um código, digite este:", bg=PAINEL, fg=SUB, font=(FONTE, 10),
                 justify="center", wraplength=340).pack(pady=(6, 0))
        caixa = tk.Frame(corpo, bg=CAMPO, highlightthickness=1, highlightbackground=BORDA); caixa.pack(pady=14)
        tk.Label(caixa, text=codigo, bg=CAMPO, fg=OURO, font=(MONO, 26, "bold"), padx=24, pady=8).pack()
        tk.Label(corpo, text="Aguardando autorização...", bg=PAINEL, fg=SUB, font=(FONTE, 9)).pack()
        b = tk.Frame(corpo, bg=PAINEL); b.pack(fill="x", pady=(16, 0)); b.columnconfigure((0, 1), weight=1, uniform="d")
        bc = Botao(b, "Copiar código", None, "neutro")
        bc.comando = lambda: self.copiar(codigo, bc)
        bc.grid(row=0, column=0, sticky="ew", padx=(0, 4))
        Botao(b, "Abrir navegador", lambda: webbrowser.open(url), "primario").grid(row=0, column=1, sticky="ew", padx=(4, 0))
        Botao(b, "Cancelar", self.cancelar_login, "neutro").grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        d.protocol("WM_DELETE_WINDOW", self.cancelar_login)
        d.update_idletasks()   # centraliza sobre a janela principal
        x = self.winfo_rootx() + (self.winfo_width() - d.winfo_reqwidth()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - d.winfo_reqheight()) // 3
        d.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    def copiar(self, texto, botao):
        self.clipboard_clear(); self.clipboard_append(texto)
        def volta():
            try: botao.config(text="Copiar código")
            except tk.TclError: pass
        botao.config(text="Copiado ✔"); self.after(1500, volta)

    def fechar_dialogo(self):
        if self.dlg:
            try: self.dlg.destroy()
            except Exception: pass
            self.dlg = None

    def cancelar_login(self):
        if self.login_t: self.login_t.cancelar.set()
        self.fechar_dialogo()

    def evento(self, e):
        if e[0] == "login_codigo": self.dialogo_login(e[1], e[2])
        elif e[0] == "login_ok":
            self.fechar_dialogo(); self.logar(f"Login feito como {e[1]}!")
        elif e[0] == "login_erro":
            self.fechar_dialogo(); messagebox.showerror("Login", e[1])

    # ----- bot -----
    def drenar(self):
        try:
            while True:
                m = self.q.get_nowait()
                self.evento(m) if isinstance(m, tuple) else self.escrever(m)
        except queue.Empty:
            pass
        vivo = self.bot is not None and self.bot.is_alive()
        if self.bot and not vivo: self.bot = None
        logado = self.logado()
        if logado: self.lbl_conta.config(text=f"✔  Logado como {CFG['nick'] or '...'}", fg=VERDE)
        else: self.lbl_conta.config(text="Você ainda não entrou na Twitch.", fg=SUB)
        self.btn_conta.config(text="Sair da conta" if logado else "Entrar com a Twitch",
                              estilo="neutro" if logado else "primario",
                              state="disabled" if vivo else "normal")
        if vivo: self.btn_run.config(text="■  Desconectar", estilo="neutro", command=self.desconectar, state="normal")
        else: self.btn_run.config(text="▶  Conectar", estilo="primario", command=self.conectar,
                                  state="normal" if logado else "disabled")
        for e in self.campos: e.config(state="disabled" if vivo else "normal")
        self.dot.config(fg=VERDE if vivo else SUB)
        self.status.config(text="Conectado" if vivo else "Desconectado")
        self.atualizar_status(vivo)
        self.after(150, self.drenar)

    def atualizar_status(self, vivo):
        """Quadrinhos 'Agora': contagem regressiva do próximo $pescar, turbo, expedição e venda agendada."""
        est = getattr(self.bot, "est", None) if vivo else None
        agora = time.time()
        fmt = lambda seg: f"{int(max(0, seg)) // 60}:{int(max(0, seg)) % 60:02d}"
        valores = {k: ("—", SUB) for k in self.tiles}
        if est:
            if not CFG["pescar"]:
                valores["pescar"] = ("desligado", SUB)
            else:
                r = est["proximo_pescar"] - agora
                valores["pescar"] = ("agora" if r <= 0 else fmt(r), OURO if r <= 10 else TXT)
            if est["fim_turbo"] > agora: valores["turbo"] = (fmt(est["fim_turbo"] - agora), ACENTO)
            if est["expedicao_ate"] > agora: valores["exped"] = (fmt(est["expedicao_ate"] - agora), ACENTO)
            if est["venda_pendente"] > agora: valores["venda"] = ("em " + fmt(est["venda_pendente"] - agora), ACENTO)
        for k, (txt, cor) in valores.items():
            lab = self.tiles[k][1]
            if lab.cget("text") != txt or str(lab.cget("fg")) != cor:
                lab.config(text=txt, fg=cor)

    def conectar(self):
        self.sync()
        CFG["canal"] = CFG["canal"].strip().lstrip("@#")
        if not CFG["canal"]:
            messagebox.showwarning("Falta o canal", "Digite o nome do canal onde quer pescar."); return
        salvar_cfg()
        self.escrever("Conectando...")
        self.bot = Bot(self.logar); self.bot.start()

    def desconectar(self):
        if self.bot: self.bot.parar.set()

    def fechar(self):
        self.sync(); salvar_cfg(); self.desconectar(); self.cancelar_login(); self.destroy()

if __name__ == "__main__":
    App().mainloop()
