"""Núcleo do LimpaCelular: conversa com o celular pelo adb e decide o que é suspeito. Só biblioteca padrão."""
import datetime as dt
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

import fabrica
from listas import ESPIOES

try:
    from _versao import VERSAO  # gerado por gerar_versao.py no build
except ImportError:
    VERSAO = "dev"

PASTA = os.path.join(os.path.expanduser("~"), "LimpaCelular")
REGISTRO = os.path.join(PASTA, "registro.txt")
WINDOWS = os.name == "nt"
CURL = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "curl.exe")

# Classes de tela das redes de anúncio. Ter a biblioteca não é problema; abrir por cima de outro app é.
ANUNCIO = re.compile(r"openadsdk|AdActivity|com\.applovin|com\.mbridge|com\.unity3d\.(services\.)?ads|"
                     r"com\.vungle|com\.ironsource|AudienceNetworkActivity|com\.fyber|com\.inmobi")
EVENTO = re.compile(r"type=(?:ACTIVITY_RESUMED|MOVE_TO_FOREGROUND) package=(\S+) class=(\S+)(?: instanceId=(\d+))?")
QUANDO = re.compile(r'time="([^"]+)"')
CRIOU = re.compile(r"(?:wm|am)_create_activity.*?\[[^\]]*?,([\w.]+)/[^\]]*?startActivityAsUser:([\w.]+)")
# Voltar do navegador ou da loja para o anúncio é o usuário tocando nele, não invasão.
VOLTA_DE_CLIQUE = {"com.android.chrome", "com.android.vending", "com.sec.android.app.sbrowser"}
# Lojas conhecidas: o que veio por elas (e a própria loja) não conta como "de fora".
LOJAS = {"com.android.vending",                                       # Google Play
         "com.sec.android.app.samsungapps",                           # Samsung Galaxy Store
         "com.huawei.appmarket", "com.hihonor.appmarket",             # Huawei, Honor
         "com.xiaomi.mipicks", "com.xiaomi.market",                   # Xiaomi
         "com.heytap.market", "com.oppo.market",                      # Oppo, Realme, OnePlus
         "com.vivo.appstore", "com.bbk.appstore",                     # vivo
         "com.transsnet.store",                                       # Tecno, Infinix
         "com.amazon.venezia",                                        # Amazon
         "org.fdroid.fdroid", "org.fdroid.basic"}                     # F-Droid
# Instaladores de fábrica/operadora: o que veio por eles conta como embarcado no aparelho.
EMBARCADORES = {"com.samsung.android.app.omcagent", "com.facebook.system"}
# Pré-instalados de fábrica dispensáveis (empurram apps ou propaganda).
DISPENSAVEIS = re.compile(r"^(com\.dti\.|com\.aura\.|com\.ironsource\.appcloud|"
                          r"com\.facebook\.(system|appmanager|services)$)")
NOME_PACOTE = re.compile(r"^[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)+$")
CONHECIDOS = os.path.join(PASTA, "conhecidos.txt")  # lista do técnico: um pacote por linha
CONFIAVEIS = os.path.join(PASTA, "confiaveis.txt")
# Adware já confirmado em aparelho real; só entra aqui o que foi visto abrindo anúncio.
ADWARE = {"com.lhs.loamhollowburrowpuzzle": 'Adware conhecido (se apresenta como "Files Service").'}
AVISO_ESPIAO = ("Converse com o cliente ANTES de remover: remover pode avisar quem instalou o espião e colocar "
                "a pessoa em risco.")
ORDEM = ["ESPIÃO", "PERIGOSO", "SUSPEITO", "CONFERIR", "DISPENSÁVEL", "OK", "CONFIADO", "BLOQUEADOR"]

COMO_LIGAR = """Para conectar o celular:
1. No celular: Configurações > Sobre o telefone > Informações do software > toque 7 vezes em "Número da versão".
2. Volte > Opções do desenvolvedor > ligue "Depuração USB".
3. Ligue o cabo (use um cabo de dados, não só de carga).
4. Na tela do celular, toque em "Permitir" quando perguntar sobre a depuração USB.
No Windows, se o celular não aparecer, instale o driver USB do fabricante (ex.: "Samsung USB Driver")."""

ACOES = {"bloquear": "Remover e bloquear", "remover": "Só remover", "desbloquear": "Desbloquear",
         "desativar": "Desativar", "reativar": "Reativar", "confiar": "Confiar neste app",
         "desconfiar": "Deixar de confiar", "abrir": "Ver no celular"}


class Erro(Exception):
    pass


# ---------------------------------------------------------------- adb

def _ambiente():
    """O PyInstaller aponta LD_LIBRARY_PATH para as bibliotecas dele; o adb não deve herdar isso."""
    env = dict(os.environ)
    if getattr(sys, "frozen", False) and not WINDOWS:
        env["LD_LIBRARY_PATH"] = env.get("LD_LIBRARY_PATH_ORIG", "")
    return env


def achar_adb():
    nome = "adb.exe" if WINDOWS else "adb"
    base = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
    for c in (os.path.join(base, "platform-tools", nome), os.path.join(PASTA, "platform-tools", nome)):
        if os.path.isfile(c):
            return c
    return shutil.which("adb")


def _certificados():
    """No AppImage o Python procura os certificados onde o Ubuntu os guarda; outras distros usam outro lugar."""
    contexto = ssl.create_default_context()
    if not WINDOWS:
        for caminho in ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt",
                        "/etc/ssl/ca-bundle.pem", "/etc/ssl/cert.pem"):
            if os.path.isfile(caminho):
                contexto.load_verify_locations(caminho)
                break
    return contexto


def baixar_adb():
    """Baixa o platform-tools oficial do Google (o programa não o distribui)."""
    so = "windows" if WINDOWS else "darwin" if sys.platform == "darwin" else "linux"
    os.makedirs(PASTA, exist_ok=True)
    destino = os.path.join(PASTA, "platform-tools.zip")
    url = f"https://dl.google.com/android/repository/platform-tools-latest-{so}.zip"
    try:
        if WINDOWS and os.path.isfile(CURL):
            # PC novo ainda não tem o certificado raiz: o Windows o instala quando o curl pede, não quando o Python pede.
            r = subprocess.run([CURL, "-sSfL", "--max-time", "600", "-o", destino, url], capture_output=True,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if r.returncode:
                raise OSError(r.stderr.decode("utf-8", "replace").strip())
        else:
            with urllib.request.urlopen(url, timeout=60, context=_certificados()) as origem, open(destino, "wb") as f:
                shutil.copyfileobj(origem, f)
        with zipfile.ZipFile(destino) as z:
            z.extractall(PASTA)
    except (OSError, zipfile.BadZipFile) as e:
        raise Erro(f"Não consegui baixar o adb. Confira a internet e tente de novo.\n{e}")
    finally:
        if os.path.exists(destino):
            os.remove(destino)
    if not WINDOWS:
        os.chmod(os.path.join(PASTA, "platform-tools", "adb"), 0o755)


def adb(*args, tempo=90):
    exe = achar_adb()
    if not exe:
        raise Erro("adb não encontrado.")
    try:
        r = subprocess.run([exe, *args], capture_output=True, timeout=tempo, stdin=subprocess.DEVNULL, env=_ambiente(),
                           creationflags=subprocess.CREATE_NO_WINDOW if WINDOWS else 0)
    except subprocess.TimeoutExpired:
        raise Erro("O celular demorou demais para responder. Desbloqueie a tela e tente de novo.")
    return (r.stdout + r.stderr).decode("utf-8", "replace").replace("\r", "")


def shell(comando):
    return adb("shell", comando)


def estados_em(saida):
    """Estado de cada aparelho em `adb devices`. Separa por TAB: no Wi-Fi o nome pode ter espaço."""
    linhas = saida.split("List of devices attached")[-1].splitlines()
    return [l.split("\t")[1].split()[0] for l in linhas if "\t" in l]


def aparelho():
    estados = estados_em(adb("devices"))
    if not estados:
        raise Erro("Nenhum celular encontrado.\n\n" + COMO_LIGAR)
    if len(estados) > 1:
        raise Erro("Há mais de um aparelho conectado. Deixe só o celular do conserto.")
    if estados[0] == "no":  # "no permissions": falta regra udev no Linux
        raise Erro("O Linux bloqueou o acesso USB. Instale as regras do Android (Ubuntu/Debian: "
                   "sudo apt install android-sdk-platform-tools-common) e reconecte o cabo.")
    if estados[0] == "unauthorized":
        raise Erro('Desbloqueie o celular e toque em "Permitir" na pergunta sobre depuração USB.')
    if estados[0] != "device":
        raise Erro(f"Celular em estado '{estados[0]}'. Reconecte o cabo.\n\n{COMO_LIGAR}")
    fab, modelo, versao = (shell(f"getprop {p}").strip() for p in
                           ("ro.product.manufacturer", "ro.product.model", "ro.build.version.release"))
    return f"{fab} {modelo} (Android {versao})"


# ---------------------------------------------------------------- análise (funções puras, testadas em teste.py)

def anuncios_invasivos(usagestats):
    """{pacote: [horários]} de telas de anúncio abertas logo depois da tela de OUTRO app."""
    achados, vistos, anterior = {}, set(), None
    for linha in usagestats.splitlines():
        m = EVENTO.search(linha)
        if not m:
            continue
        pacote, classe, instancia = m.groups()
        t = QUANDO.search(linha)
        quando = t.group(1) if t else "?"
        chave = (quando, pacote, classe, instancia)
        if chave in vistos:  # o dumpsys repete eventos em mais de uma seção
            continue
        vistos.add(chave)
        if ANUNCIO.search(classe) and anterior not in (None, pacote) and anterior not in VOLTA_DE_CLIQUE:
            achados.setdefault(pacote, []).append(quando)
        anterior = pacote
    return achados


def telas_abertas_em_outros(eventos):
    """{pacote: quantas vezes abriu navegador ou painel de ajustes}. Só serve de evidência extra."""
    total = {}
    for linha in eventos.splitlines():
        m = CRIOU.search(linha)
        if m and m.group(1) != m.group(2) and (
                (m.group(1) in VOLTA_DE_CLIQUE and "action.VIEW" in linha) or "SettingsPanelActivity" in linha):
            total[m.group(2)] = total.get(m.group(2), 0) + 1
    return total


def ler_pacotes(dumpsys):
    """{pacote: {instalado, versao, desativado}} a partir de `dumpsys package packages`."""
    info = {}
    for bloco in re.split(r"\n(?=  Package \[)", dumpsys):
        m = re.match(r"\s*Package \[([\w.]+)\]", bloco)
        if not m or m.group(1) in info:  # a primeira entrada é a ativa; depois vem a cópia de fábrica
            continue
        def campo(regex):
            r = re.search(regex, bloco)
            return r.group(1) if r else ""
        info[m.group(1)] = {"instalado": campo(r"firstInstallTime=([\d\- :]+)").strip(),
                            "versao": campo(r"versionName=([^\n]*)").strip(),
                            "desativado": campo(r"User 0:.*?enabled=(\d)") in ("2", "3", "4"),
                            "tela_cheia": "android.permission.USE_FULL_SCREEN_INTENT: granted=true" in bloco,
                            "pede_instalar": "android.permission.REQUEST_INSTALL_PACKAGES" in bloco,
                            "pede_sobrepor": "android.permission.SYSTEM_ALERT_WINDOW" in bloco}
    return info


def data(texto):
    try:
        return dt.datetime.strptime(texto, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def classificar(d, agora):
    """d = dados coletados do celular. Devolve a lista de apps, do mais grave para o menos."""
    apps = []
    alvos = dict(d["terceiros"])
    alvos.update({p: "" for p in d["pacotes"] if DISPENSAVEIS.match(p) and p in d["instalados"]})
    for pacote, loja in alvos.items():
        info = d["pacotes"].get(pacote, {"instalado": "", "versao": "", "desativado": False})
        fabrica = pacote not in d["terceiros"]
        motivos, contexto, so_origem = [], [], False
        quando = data(info["instalado"])
        # Sem loja e sem sinal de fábrica (os de fábrica têm data de 2008/2009 ou o instalador da operadora).
        # shortcut: a própria loja é reconhecida só pelo nome do pacote; conferir a assinatura se houver abuso.
        de_fora = (not fabrica and loja not in LOJAS | EMBARCADORES and pacote not in LOJAS
                   and not (quando and quando.year < 2010))
        sobrepoe = pacote in d["sobrepor"] or de_fora and info.get("pede_sobrepor", False)
        # Permissão só declarada no manifesto pesa apenas para quem veio de fora; nas lojas, só a já concedida.
        instala = pacote in d["instala"] or de_fora and info.get("pede_instalar", False)
        # Outras formas de abrir tela sozinho ou espiar; só pesam em quem veio de fora (nas lojas há muito app honesto).
        riscos = [(curto, linha) for tem, curto, linha in (
            (pacote in d["acessibilidade"], "controla a tela (acessibilidade)",
             "Usa acessibilidade (controla a tela)."),
            (pacote in d["notificacoes"], "lê as notificações", "Lê as notificações do celular."),
            (info.get("tela_cheia"), "pode abrir uma tela inteira sozinho",
             "Pode abrir uma tela inteira sozinho (aviso em tela cheia)."),
        ) if de_fora and tem]
        vezes = d["anuncios"].get(pacote, [])
        if vezes:
            motivos.append(f"Abriu anúncio por cima de outra tela {len(vezes)}x (última: {vezes[-1]}).")
        if pacote in d["externas"] and vezes:
            motivos.append(f"Abriu navegador ou ajustes sozinho {d['externas'][pacote]}x.")
        if not fabrica:
            if d["com_icone"] and pacote not in d["com_icone"] and not info["desativado"]:
                contexto.append("Não tem ícone (fica escondido).")
            if de_fora:
                contexto.append("Instalado por fora da loja e não veio com o aparelho.")
            if sobrepoe:
                contexto.append("Pode aparecer por cima de outros apps.")
            for chave, texto in (("acessibilidade", "Usa acessibilidade (controla a tela)."),
                                 ("admin", "É administrador do aparelho.")):
                if pacote in d[chave]:
                    contexto.append(texto)
        if instala and not fabrica:
            contexto.append("Pode instalar outros apps.")
        contexto += [linha for _, linha in riscos if linha not in contexto]
        recente = quando and (agora - quando).days <= 30
        if info["versao"] == "bloqueio":
            nivel, motivos, contexto = "BLOQUEADOR", ["App vazio que impede a volta de um adware. Não remova."], []
        elif pacote in d["espioes"]:
            nivel = "ESPIÃO"
            motivos[:0] = [f"App de espionagem conhecido: {d['espioes'][pacote]} (fonte: Echap, CC-BY).",
                           AVISO_ESPIAO]
        elif pacote in d.get("confiaveis", ()):  # depois do espião: confiança não esconde espionagem
            nivel = "CONFIADO"
            motivos.insert(0, "Você marcou como confiável.")
        elif pacote in d["conhecidos"]:
            nivel = "PERIGOSO"
            motivos.insert(0, d["conhecidos"][pacote])
        elif len(vezes) >= 3:
            nivel = "PERIGOSO"
        elif vezes:
            nivel = "SUSPEITO"
        elif fabrica:
            nivel = "DISPENSÁVEL"
            motivos.append("Veio de fábrica; costuma empurrar apps ou propaganda.")
        elif de_fora and (sobrepoe or instala or riscos):
            nivel, so_origem = "SUSPEITO", True
            # o título já diz; não repetir nos detalhes
            repetidas = ["Instalado por fora da loja e não veio com o aparelho."]
            if sobrepoe or instala:
                titulo = ("desenha por cima de outros apps e instala apps." if sobrepoe and instala else
                          "desenha por cima de outros apps." if sobrepoe else "pode instalar outros apps.")
                repetidas += ["Pode aparecer por cima de outros apps.", "Pode instalar outros apps."]
            else:
                titulo = " e ".join(curto for curto, _ in riscos) + "."
                repetidas += [linha for _, linha in riscos]
            motivos.insert(0, "Veio de fora das lojas e " + titulo)
            contexto = [c for c in contexto if c not in repetidas]
        else:
            nivel = "CONFERIR" if de_fora or len(contexto) >= 2 else "OK"
        if recente:
            contexto.append("Instalado nos últimos 30 dias.")
        apps.append({"pacote": pacote, "nivel": nivel, "motivos": motivos + contexto, "fabrica": fabrica,
                     # O botão automático só desativa (dá para voltar) quando não há prova, só a origem.
                     "acao_auto": "desativar" if fabrica or so_origem else "bloquear",
                     "instalado": info["instalado"][:16], "desativado": info["desativado"],
                     "loja": "fábrica" if fabrica else loja})
    # App instalado junto de um perigoso costuma ser a porta de entrada.
    for mau in [a for a in apps if a["nivel"] == "PERIGOSO"]:
        for a in apps:
            x, y = data(a["instalado"] + ":00"), data(mau["instalado"] + ":00")
            if a["nivel"] in ("OK", "CONFERIR") and x and y and abs((x - y).total_seconds()) <= 900:
                a["nivel"] = "SUSPEITO"
                a["acao_auto"] = "desativar" if a["fabrica"] else "bloquear"
                a["motivos"].insert(0, f"Instalado quase junto com {mau['pacote']} (possível porta de entrada).")
    return sorted(apps, key=lambda a: (ORDEM.index(a["nivel"]), a["pacote"]))


def pacotes_em(texto):
    return set(re.findall(r"^([A-Za-z]\w*(?:\.\w+)+)\s*$", texto, re.M))


def pouco_historico(usagestats):
    """Com quase nenhuma tela registrada, "nenhum anúncio" não quer dizer nada."""
    return sum(1 for linha in usagestats.splitlines() if EVENTO.search(linha)) < 20


def coletar():
    terceiros = dict(re.findall(r"^package:(\S+)\s+installer=(\S+)", shell("pm list packages -3 -i"), re.M))
    if not terceiros:
        raise Erro("Não consegui ler a lista de apps do celular.")
    admins = shell("dumpsys device_policy")
    historico = shell("dumpsys usagestats")
    return {
        "terceiros": terceiros,
        "instalados": set(re.findall(r"^package:(\S+)", shell("pm list packages --user 0"), re.M)),
        "pacotes": ler_pacotes(shell("dumpsys package packages")),
        "com_icone": set(re.findall(r"^\s*([\w.]+)/", shell(
            "cmd package query-activities --brief -a android.intent.action.MAIN "
            "-c android.intent.category.LAUNCHER"), re.M)),
        "sobrepor": pacotes_em(shell("appops query-op SYSTEM_ALERT_WINDOW allow")),
        "instala": pacotes_em(shell("appops query-op REQUEST_INSTALL_PACKAGES allow")),
        "acessibilidade": set(re.findall(r"([\w.]+)/", shell("settings get secure enabled_accessibility_services"))),
        "notificacoes": set(re.findall(r"([\w.]+)/", shell("settings get secure enabled_notification_listeners"))),
        "admin": set(re.findall(r"^\s+([\w.]+)/[\w.$]+:\s*$", admins, re.M)),
        "anuncios": anuncios_invasivos(historico),
        "pouco_historico": pouco_historico(historico),
        "externas": telas_abertas_em_outros(shell("logcat -d -b events")),
        "espioes": ESPIOES,
        "confiaveis": ler_lista(CONFIAVEIS),
        "conhecidos": {**ADWARE, **{p: "Você já removeu este app de outro celular." for p in ler_lista(CONHECIDOS)}},
    }


def ler_lista(caminho):
    try:
        with open(caminho, encoding="utf-8") as f:
            return {linha.strip() for linha in f if NOME_PACOTE.match(linha.strip())}
    except FileNotFoundError:
        return set()


def anotar(caminho, pacote, incluir=True):
    """Põe ou tira um pacote de uma das listas do técnico."""
    lista = ler_lista(caminho)
    nova = lista | {pacote} if incluir else lista - {pacote}
    if nova != lista:
        os.makedirs(PASTA, exist_ok=True)
        with open(caminho, "w", encoding="utf-8") as f:
            f.write("".join(p + "\n" for p in sorted(nova)))


def verificar():
    nome = aparelho()
    dados = coletar()
    if dados["pouco_historico"]:
        nome += (" [ATENÇÃO: quase sem histórico de telas. Use o celular por um tempo (ou espere o anúncio "
                 "aparecer) e verifique de novo]")
    return nome, classificar(dados, dt.datetime.now())


def relatorio(nome, apps):
    linhas = [f"LimpaCelular {VERSAO} - {nome} - {dt.datetime.now():%d/%m/%Y %H:%M}", ""]
    for a in apps:
        if a["nivel"] != "OK":
            linhas.append(f"[{a['nivel']}] {a['pacote']}  (instalado {a['instalado']}, origem {a['loja']})")
            linhas += [f"    - {m}" for m in a["motivos"]]
    linhas.append(f"\n{sum(a['nivel'] == 'OK' for a in apps)} apps sem nada de estranho.")
    return "\n".join(linhas)


def na_tela():
    m = re.search(r"mCurrentFocus=Window\{\S+ \S+ ([\w.]+)/([\w.$]+)", shell("dumpsys window"))
    if not m:
        return None, "Não deu para ver. Desbloqueie a tela e tente enquanto o anúncio aparece."
    aviso = "\n\nÉ uma TELA DE ANÚNCIO." if ANUNCIO.search(m.group(2)) else ""
    return m.group(1), f"Na tela agora: {m.group(1)}{aviso}"


# ---------------------------------------------------------------- ações no celular

def registrar(texto):
    os.makedirs(PASTA, exist_ok=True)
    with open(REGISTRO, "a", encoding="utf-8") as f:
        f.write(f"{dt.datetime.now():%d/%m/%Y %H:%M:%S}  {texto}\n")


def _conferir(pacote, saida):
    if "DEVICE_POLICY_MANAGER" in saida:
        raise Erro(f"{pacote} é administrador do aparelho. No celular, desative em Configurações > Segurança > "
                   "Apps de administração do dispositivo, e tente de novo.")
    if re.search(r"Failure|Error|Exception", saida):
        raise Erro(f"{pacote}: {saida[:300]}")


def agir(acao, app):
    p = app["pacote"]
    if not NOME_PACOTE.match(p):
        raise Erro(f"Nome de pacote estranho, ignorado: {p!r}")
    if (app["nivel"] == "BLOQUEADOR") != (acao == "desbloquear") and acao != "abrir":
        raise Erro(f"{p}: bloqueadores só aceitam 'Desbloquear', e os demais apps não o aceitam.")
    if acao in ("confiar", "desconfiar"):  # só mexe nas listas deste computador
        if app["nivel"] == "ESPIÃO":
            raise Erro(f"{p} está na lista de espionagem e não pode ser marcado como confiável.")
        anotar(CONFIAVEIS, p, acao == "confiar")
        if acao == "confiar":
            anotar(CONHECIDOS, p, incluir=False)
        registrar(f"{acao} {p}")
        return
    if app["fabrica"] and acao == "bloquear":
        raise Erro(f"{p} é de fábrica e não pode ser bloqueado. Use 'Só remover'.")
    if acao == "abrir":
        _conferir(p, shell(f"am start -a android.settings.APPLICATION_DETAILS_SETTINGS -d package:{p}"))
        return
    if acao == "desativar":
        saida = shell(f"pm disable-user --user 0 {p}")
    elif acao == "reativar":
        saida = shell(f"pm enable {p}")
    elif app["fabrica"]:  # remover app de fábrica: sai só para o usuário e dá para desfazer
        saida = shell(f"pm uninstall --user 0 {p}")
    else:
        saida = adb("uninstall", p)
    desfazer = f"  | desfazer: adb shell cmd package install-existing {p}" if app["fabrica"] else ""
    registrar(f"{acao} {p}: {saida.strip()}{desfazer}")
    _conferir(p, saida)
    if acao == "bloquear":
        instalar_bloqueador(p)


def instalar_bloqueador(pacote):
    with tempfile.TemporaryDirectory() as pasta:
        caminho = os.path.join(pasta, "bloqueador.apk")
        with open(caminho, "wb") as f:
            f.write(fabrica.criar_bloqueador(pacote))
        saida = adb("install", caminho, tempo=180)
    registrar(f"bloqueador {pacote}: {saida.strip().splitlines()[-1] if saida.strip() else 'sem resposta'}")
    if "Success" not in saida:
        raise Erro(f"{pacote} foi removido, mas o bloqueador não entrou. Veja se o celular (ou o antivírus) "
                   f"pediu confirmação.\n{saida[-300:]}")


def confirmacao(acao, apps):
    """Texto da pergunta antes de mexer no celular."""
    texto = "\n".join(a["pacote"] for a in apps)
    if any(a["nivel"] == "ESPIÃO" for a in apps):
        texto = f"ATENÇÃO, app de espionagem. {AVISO_ESPIAO}\n\n{texto}"
    if acao == "confiar":
        texto += "\n\nEle deixa de ser apontado em todos os celulares verificados neste computador."
    if acao in ("bloquear", "remover"):
        texto += "\n\nOs dados desses apps no celular serão apagados."
    if any(a["fabrica"] for a in apps) and acao == "remover":
        texto += "\nHá app de fábrica: ele sai só para o usuário, e o comando para desfazer fica no registro."
    if acao == "bloquear":
        texto += "\nEntra no lugar um app vazio, sem ícone, que impede a reinstalação."
    return texto


BOTAO_LIMPAR = "Limpar tudo que for suspeito"


def alvos_da_limpeza(apps):
    """O que o botão automático mexe: só o que abriu anúncio invasivo ou chegou junto com quem abriu."""
    return [a for a in apps if a["nivel"] in ("PERIGOSO", "SUSPEITO")]


def confirmacao_limpeza(alvos):
    linhas = []
    for a in alvos:
        o_que = "desativar, dá para reativar" if a["acao_auto"] == "desativar" else "remover e bloquear"
        linhas.append(f"{a['pacote']}  [{a['nivel']}: {o_que}]\n    {a['motivos'][0]}")
    return "\n".join(linhas) + "\n\nOs dados dos apps removidos serão apagados."


def executar(acao, apps):
    """Aplica a ação em cada app ("limpar" escolhe a ação por app). Devolve (nova verificação ou None, mensagem)."""
    erros = []
    for a in apps:
        try:
            agir(a["acao_auto"] if acao == "limpar" else acao, a)
            # Bloqueio manual é decisão do técnico; no automático só entra o que foi pego (não o "suspeito").
            if acao == "bloquear" and a["nivel"] != "ESPIÃO" or acao == "limpar" and a["nivel"] == "PERIGOSO" \
                    and not a["fabrica"]:
                anotar(CONHECIDOS, a["pacote"])
            elif acao == "desbloquear":
                anotar(CONHECIDOS, a["pacote"], incluir=False)
        except Erro as e:
            erros.append(str(e))
    if acao == "abrir":
        return None, "\n".join(erros) or "Veja o nome e o ícone na tela do celular."
    mensagem = "\n\n".join(erros) or "Feito."
    bloqueou = acao == "bloquear" or acao == "limpar" and any(a["acao_auto"] == "bloquear" for a in apps)
    if bloqueou and not erros:
        mensagem = ('Removido e bloqueado.\n\nSe o antivírus acusar o app "Bloqueado: ...", escolha Ignorar: '
                    "ele é vazio, mas usa o mesmo nome do app removido.")
    return verificar(), mensagem


def resumo(nome, apps):
    graves = sum(a["nivel"] in ("PERIGOSO", "SUSPEITO") for a in apps)
    espioes = sum(a["nivel"] == "ESPIÃO" for a in apps)
    aviso = f"ATENÇÃO: {espioes} app(s) de ESPIONAGEM; converse com o cliente antes de remover. " if espioes else ""
    return aviso + f"{nome}: " + (f"{graves} app(s) perigoso(s) ou suspeito(s)." if graves else
                          "nenhum adware pego no registro recente. Se ainda há anúncio, use 'Quem está na tela?'.")


def visiveis(apps, todos):
    return [a for a in apps if todos or a["nivel"] not in ("OK", "CONFIADO", "BLOQUEADOR")]


def salvar_relatorio(nome, apps):
    os.makedirs(PASTA, exist_ok=True)
    caminho = os.path.join(PASTA, f"relatorio-{dt.datetime.now():%Y%m%d-%H%M%S}.txt")
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(relatorio(nome, apps))
    return f"Relatório salvo em:\n{caminho}\n\nRegistro das remoções:\n{REGISTRO}"
