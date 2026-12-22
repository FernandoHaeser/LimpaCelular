"""python teste.py: confere a análise com linhas reais do caso que originou o programa. Não precisa de celular."""
import datetime as dt

from nucleo import (Erro, agir, anuncios_invasivos, classificar, ler_pacotes, telas_abertas_em_outros)

ADW, JOGO, LEITOR = "com.lhs.loamhollowburrowpuzzle", "com.exemplo.jogo", "pdf.pdfreader.viewer.editor.free"


def ev(hora, pacote, classe):
    return f'    time="2026-12-19 {hora}" type=ACTIVITY_RESUMED package={pacote} class={classe} instanceId=1 flags=0x0'


TT = "com.bytedance.sdk.openadsdk.activity.single.TTVideoTerActivity"
linhas = []
for i in range(3):  # anúncio do nada, em cima da tela inicial
    linhas += [ev(f"12:4{i}:00", "com.sec.android.app.launcher", "x.Launcher"), ev(f"12:4{i}:05", ADW, TT)]
linhas += [ev("12:50:00", JOGO, "com.exemplo.Main"),  # jogo com anúncio normal
           ev("12:50:10", JOGO, "com.google.android.gms.ads.AdActivity"),
           ev("12:50:20", "com.android.chrome", "x.Chrome"),  # clicou no anúncio e voltou
           ev("12:50:30", JOGO, "com.google.android.gms.ads.AdActivity")]
achados = anuncios_invasivos("\n".join(linhas + linhas))  # repetido, como no dumpsys
assert list(achados) == [ADW] and len(achados[ADW]) == 3, achados

eventos = ("12-19 12:49:14.667 5373 7911 I wm_create_activity: [0,201427393,452,com.android.chrome/com.google."
           "android.apps.chrome.IntentDispatcher,android.intent.action.VIEW,NULL,https://x/...,8388608,"
           f"startActivityAsUser:{ADW}:-1]\n"
           "12-19 12:49:04.451 5373 7834 I wm_create_activity: [0,85780587,456,com.android.settings/.panel."
           "SettingsPanelActivity,android.settings.panel.action.WIFI,NULL,NULL,276824064,"
           f"startActivityAsUser:{ADW}:-1]")
assert telas_abertas_em_outros(eventos) == {ADW: 2}

pacotes = ler_pacotes(f"""Packages:
  Package [{ADW}] (1a):
    versionName=2.1
    firstInstallTime=2026-12-15 10:24:42
    User 0: ceDataInode=1 installed=true enabled=0 instant=false
  Package [{LEITOR}] (2b):
    versionName=2.2.1
    firstInstallTime=2026-12-15 10:21:44
    User 0: ceDataInode=1 installed=true enabled=4 instant=false
""")
assert pacotes[ADW]["instalado"] == "2026-12-15 10:24:42" and pacotes[LEITOR]["desativado"]
pacotes[JOGO] = {"instalado": "2025-01-01 00:00:00", "versao": "1", "desativado": False}
pacotes["com.bloq"] = {"instalado": "2026-12-19 00:00:00", "versao": "bloqueio", "desativado": False}
pacotes["com.dti.samsung"] = {"instalado": "2008-12-31 13:00:00", "versao": "8", "desativado": False}

loja = "com.android.vending"
dados = {"terceiros": {ADW: loja, JOGO: loja, LEITOR: loja, "com.bloq": "null"}, "pacotes": pacotes,
         "instalados": set(pacotes), "com_icone": {JOGO, LEITOR, ADW}, "sobrepor": set(), "instala": set(),
         "acessibilidade": set(), "notificacoes": set(), "admin": set(), "anuncios": achados, "externas": {ADW: 2},
         "espioes": {}, "conhecidos": {}}
apps = {a["pacote"]: a for a in classificar(dados, dt.datetime(2026, 12, 19, 13, 0))}
assert {p: a["nivel"] for p, a in apps.items()} == {
    ADW: "PERIGOSO", LEITOR: "SUSPEITO", JOGO: "OK", "com.bloq": "BLOQUEADOR", "com.dti.samsung": "DISPENSÁVEL"}, apps

for app in (apps["com.bloq"], {"pacote": "a.b; reboot", "nivel": "OK", "fabrica": False}):
    try:
        agir("remover", app)
        raise AssertionError("deveria ter recusado " + app["pacote"])
    except Erro:
        pass
# O botão automático só mexe no que é perigoso ou suspeito.
from nucleo import alvos_da_limpeza

assert {a["pacote"] for a in alvos_da_limpeza(apps.values())} == {ADW, LEITOR}
# Listas: conhecido vira PERIGOSO sem rastro; espião fica fora do botão automático.
listados = classificar(dict(dados, anuncios={}, externas={}, conhecidos={ADW: "conhecido"},
                            espioes={JOGO: "Espião X"}), dt.datetime(2026, 12, 19, 13, 0))
niveis = {a["pacote"]: a["nivel"] for a in listados}
assert niveis[ADW] == "PERIGOSO" and niveis[JOGO] == "ESPIÃO" and niveis["com.bloq"] == "BLOQUEADOR", niveis
assert JOGO not in {a["pacote"] for a in alvos_da_limpeza(listados)}

import os
import tempfile

import nucleo

with tempfile.TemporaryDirectory() as pasta:
    nucleo.PASTA, nucleo.CONHECIDOS = pasta, os.path.join(pasta, "conhecidos.txt")
    nucleo.CONFIAVEIS = os.path.join(pasta, "confiaveis.txt")
    nucleo.REGISTRO = os.path.join(pasta, "registro.txt")
    nucleo.anotar(nucleo.CONHECIDOS, ADW)
    assert nucleo.ler_lista(nucleo.CONHECIDOS) == {ADW}
    agir("confiar", apps[ADW])  # confiar tira da lista de conhecidos, sem tocar no celular
    assert nucleo.ler_lista(nucleo.CONHECIDOS) == set() and nucleo.ler_lista(nucleo.CONFIAVEIS) == {ADW}
    agir("desconfiar", apps[ADW])
    assert nucleo.ler_lista(nucleo.CONFIAVEIS) == set()

# Confiado some dos alertas e do botão automático; espião continua aparecendo.
r = classificar(dict(dados, confiaveis={ADW, JOGO}, espioes={JOGO: "Espião X"}), dt.datetime(2026, 12, 19, 13, 0))
niveis = {a["pacote"]: a["nivel"] for a in r}
assert niveis[ADW] == "CONFIADO" and niveis[JOGO] == "ESPIÃO", niveis
assert ADW not in {a["pacote"] for a in alvos_da_limpeza(r) + nucleo.visiveis(r, False)}
assert len(nucleo.ESPIOES) > 100
# Por fora da loja: com poder de instalar é suspeito (só desativa); sem ele, conferir; embarcado, nada.
novo = {"instalado": "2026-01-01 10:00:00", "versao": "1", "desativado": False}
fora = dict(dados, anuncios={}, externas={}, com_icone=set(),
            terceiros={"com.solto.loja": "null", "com.solto.app": "com.google.android.packageinstaller",
                       "com.operadora.app": "com.samsung.android.app.omcagent", "com.fabrica.dicas": "null"},
            pacotes={"com.solto.loja": dict(novo, pede_instalar=True), "com.solto.app": novo, "com.operadora.app": novo,
                     "com.fabrica.dicas": dict(novo, instalado="2008-12-31 13:00:00")}, instalados=set())
r = {a["pacote"]: a for a in classificar(fora, dt.datetime(2026, 12, 19, 13, 0))}
assert [r[p]["nivel"] for p in ("com.solto.loja", "com.solto.app", "com.operadora.app", "com.fabrica.dicas")] == \
    ["SUSPEITO", "CONFERIR", "OK", "OK"], r
assert r["com.solto.loja"]["acao_auto"] == "desativar" and apps[ADW]["acao_auto"] == "bloquear"

# App da Play Store que só declara as permissões não é marcado.
play = dict(fora, terceiros={"com.play.app": "com.android.vending"},
            pacotes={"com.play.app": dict(novo, pede_sobrepor=True, pede_instalar=True)})
assert classificar(play, dt.datetime(2026, 12, 19, 13, 0))[0]["nivel"] == "OK"

# Sobreposição por fora da loja é suspeito; o que veio do F-Droid/Galaxy Store, e a própria loja, não.
lojas = dict(fora, terceiros={"com.solto.tela": "null", "com.fdroid.app": "org.fdroid.fdroid",
                              "com.galaxy.app": "com.sec.android.app.samsungapps", "org.fdroid.fdroid": "null"},
             pacotes={p: dict(novo, pede_sobrepor=p != "org.fdroid.fdroid", pede_instalar=p == "org.fdroid.fdroid")
                      for p in ("com.solto.tela", "com.fdroid.app", "com.galaxy.app", "org.fdroid.fdroid")})
r = {a["pacote"]: a for a in classificar(lojas, dt.datetime(2026, 12, 19, 13, 0))}
assert r["com.solto.tela"]["nivel"] == "SUSPEITO" and r["com.solto.tela"]["acao_auto"] == "desativar", r
assert all(r[p]["nivel"] == "OK" for p in ("com.fdroid.app", "com.galaxy.app", "org.fdroid.fdroid")), r
assert nucleo.estados_em("List of devices attached\nadb-X-Y (2)._adb-tls-connect._tcp\tdevice\n\n") == ["device"]
assert nucleo.estados_em("List of devices attached\nABC\tno permissions (udev); see [x]\n") == ["no"]
from gerar_versao import normalizar

assert normalizar("v1.2.3") == ("1.2.3", (1, 2, 3, 0)) and normalizar("365337a")[1] == (0, 0, 0, 0)
assert normalizar("2.0-rc1") == ("2.0-rc1", (2, 0, 0, 0))
try:
    normalizar("1'); import os #")
    raise AssertionError("deveria recusar")
except SystemExit:
    pass
import os, sys, tempfile, types, zipfile
import nucleo


def curl_falso(args, **_):
    with zipfile.ZipFile(args[args.index("-o") + 1], "w") as z:
        z.writestr("platform-tools/adb.exe", "x")
    return types.SimpleNamespace(returncode=0, stderr=b"")


antes = nucleo.WINDOWS, nucleo.CURL, nucleo.PASTA, nucleo.subprocess.run
with tempfile.TemporaryDirectory() as pasta:
    nucleo.WINDOWS, nucleo.CURL, nucleo.PASTA, nucleo.subprocess.run = True, sys.executable, pasta, curl_falso
    nucleo.baixar_adb()
    assert os.path.isfile(os.path.join(pasta, "platform-tools", "adb.exe"))
    nucleo.subprocess.run = lambda *a, **k: types.SimpleNamespace(returncode=60, stderr=b"certificado")
    try:
        nucleo.baixar_adb()
        raise AssertionError("deveria falhar")
    except nucleo.Erro as e:
        assert "certificado" in str(e)
nucleo.WINDOWS, nucleo.CURL, nucleo.PASTA, nucleo.subprocess.run = antes
# acessibilidade, notificações e tela cheia: acusam quem veio de fora; em app de loja ou de fábrica nada muda
FORA, LOJA_APP, FAB = "com.fora.ajuda", "com.loja.relogio", "com.dti.fabrica"
base = dict(instalado="2026-01-05 10:00:00", versao="1", desativado=False)
d = dict(terceiros={FORA: "null", LOJA_APP: "com.android.vending"}, instalados={FORA, LOJA_APP, FAB},
         pacotes={FORA: base, LOJA_APP: dict(base, tela_cheia=True), FAB: dict(base, tela_cheia=True)},
         com_icone={FORA, LOJA_APP, FAB}, sobrepor=set(), instala=set(), acessibilidade={FORA}, admin=set(),
         notificacoes={LOJA_APP, FAB}, anuncios={}, externas={}, espioes={}, conhecidos={})
r = {a["pacote"]: a for a in nucleo.classificar(d, dt.datetime(2026, 12, 1))}
assert r[FORA]["nivel"] == "SUSPEITO" and r[FORA]["acao_auto"] == "desativar", r[FORA]
assert r[FORA]["motivos"] == ["Veio de fora das lojas e controla a tela (acessibilidade)."], r[FORA]
assert r[LOJA_APP]["nivel"] == "OK" and r[LOJA_APP]["motivos"] == [], r[LOJA_APP]
assert r[FAB]["nivel"] == "DISPENSÁVEL" and len(r[FAB]["motivos"]) == 1, r[FAB]
d["acessibilidade"], d["pacotes"][FORA] = set(), dict(base, tela_cheia=True, pede_sobrepor=True)
a = {a["pacote"]: a for a in nucleo.classificar(d, dt.datetime(2026, 12, 1))}[FORA]
assert a["motivos"] == ["Veio de fora das lojas e desenha por cima de outros apps.",
                        "Pode abrir uma tela inteira sozinho (aviso em tela cheia)."], a
print("tudo certo")

# A fábrica gera um zip válido, com o bloco de assinatura v2 no lugar.
import io
import zipfile

from fabrica import criar_bloqueador

apk = criar_bloqueador(ADW)
assert b"APK Sig Block 42" in apk and zipfile.ZipFile(io.BytesIO(apk)).namelist() == ["AndroidManifest.xml"]
print("fábrica ok")

# Linha de comando (usada pela skill): sem --sim nada muda, e --limpar não toca em espião.
import limpacelular

chamadas = []
antes = nucleo.verificar, nucleo.adb, nucleo.PASTA, nucleo.REGISTRO, nucleo.CONHECIDOS
solto = {"pacote": "com.solto.tela", "nivel": "SUSPEITO", "acao_auto": "desativar", "fabrica": False, "loja": "null",
         "instalado": "2026-01-01 10:00", "desativado": False, "motivos": ["Veio de fora das lojas."]}
tela = [solto, dict(solto, pacote="com.espiao", nivel="ESPIÃO")]
with tempfile.TemporaryDirectory() as pasta:
    nucleo.verificar = lambda: ("celular", tela)
    nucleo.adb = lambda *a, **k: chamadas.append(a) or "ok"
    nucleo.PASTA, nucleo.REGISTRO = pasta, os.path.join(pasta, "registro.txt")
    nucleo.CONHECIDOS = os.path.join(pasta, "conhecidos.txt")
    for args in (["--limpar"], ["--remover", "com.solto.tela"], ["--bloquear", "com.espiao"]):
        assert "Nada foi feito" in limpacelular.comando(args)
    assert "com.espiao" not in limpacelular.comando(["--limpar"])
    for args in (["--limpar", "--sim"], ["--limpar", "com.espiao", "--sim"], ["--remover", "--sim"],
                 ["--remvoer", "com.solto.tela"], ["--remover", "com.nao.existe", "--sim"], ["--sim"]):
        try:
            limpacelular.comando(args)
            raise AssertionError(f"deveria recusar {args}")
        except nucleo.Erro:
            pass
    for args in (["--limpar"], ["--remover", "com.solto.tela"]):
        assert limpacelular.comando(args, lambda _: False) == "Nada foi feito."
    assert chamadas == []
    assert limpacelular.comando(["--desativar", "com.solto.tela"], lambda _: True).startswith("Feito.")
    assert chamadas == [("shell", "pm disable-user --user 0 com.solto.tela")]
    chamadas.clear()
    assert "--limpar com.solto.tela=desativar --sim" in limpacelular.comando(["--limpar"])
    solto["acao_auto"] = "bloquear"  # o app piorou entre a prévia e o --sim
    for args in (["--limpar", "com.solto.tela=desativar", "--sim"], ["--limpar", "com.solto.tela", "--sim"]):
        try:
            limpacelular.comando(args)
            raise AssertionError(f"deveria recusar {args}")
        except nucleo.Erro:
            pass
    assert chamadas == []
    solto["acao_auto"] = "desativar"
    saida = limpacelular.comando(["--limpar", "com.solto.tela=desativar", "--sim"])
    assert chamadas == [("shell", "pm disable-user --user 0 com.solto.tela")] and saida.startswith("Feito."), saida
nucleo.verificar, nucleo.adb, nucleo.PASTA, nucleo.REGISTRO, nucleo.CONHECIDOS = antes

# No macOS o adb é o pacote darwin.
urls = []


def sem_rede(url, **_):
    urls.append(url)
    raise OSError("sem rede")


antes = nucleo.WINDOWS, nucleo.PASTA, nucleo.urllib.request.urlopen, sys.platform
with tempfile.TemporaryDirectory() as pasta:
    nucleo.WINDOWS, nucleo.PASTA, nucleo.urllib.request.urlopen, sys.platform = False, pasta, sem_rede, "darwin"
    try:
        nucleo.baixar_adb()
    except nucleo.Erro:
        pass
nucleo.WINDOWS, nucleo.PASTA, nucleo.urllib.request.urlopen, sys.platform = antes
assert urls[0].endswith("platform-tools-latest-darwin.zip"), urls
print("linha de comando ok")
