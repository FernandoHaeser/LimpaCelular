"""Janela em Qt (PySide6), a mesma no Windows e no Linux: cartões, tema claro/escuro e poucas ações à vista."""
import datetime as dt
import os
import re
import sys
import threading

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QMainWindow, QMenu,
                               QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QStackedWidget, QVBoxLayout,
                               QWidget)

import nucleo

# Cores por função (não por nome), com contraste mínimo de 4,5:1 no texto.
TEMAS = {
    False: dict(fundo="#f4f5f8", cartao="#ffffff", borda="#e1e4ea", texto="#1a1c22", apagado="#585e6b",
                destaque="#2158d6", destaque_texto="#ffffff", perigo="#c62828", perigo_sobre="#a91f1f",
                suave="#eceef3", aviso="#fff3cf", aviso_texto="#5f4600"),
    True: dict(fundo="#15161a", cartao="#1f2127", borda="#32353f", texto="#eceef3", apagado="#a9aebb",
               destaque="#7aa7ff", destaque_texto="#0b1220", perigo="#c93434", perigo_sobre="#dc4545",
               suave="#2a2d35", aviso="#3a3015", aviso_texto="#f5dc8c"),
}
SELOS = {  # nível: (rótulo, (fundo, texto) claro, (fundo, texto) escuro)
    "ESPIÃO": ("Espião", ("#f0e0fa", "#661a8f"), ("#3b2149", "#e5bdf7")),
    "PERIGOSO": ("Perigoso", ("#fde2e2", "#9e1414"), ("#48201f", "#ffb4ae")),
    "SUSPEITO": ("Suspeito", ("#ffe9ca", "#804400"), ("#452f12", "#ffcb85")),
    "CONFERIR": ("Conferir", ("#fff4bd", "#665000"), ("#3d3612", "#f4e27c")),
    "DISPENSÁVEL": ("Dispensável", ("#e7e9ee", "#424754"), ("#30333c", "#c6cad4")),
    "OK": ("Sem alerta", ("#dcf2e5", "#125f37"), ("#163626", "#8fdcb0")),
    "CONFIADO": ("Confiado", ("#dde9fd", "#1a489f"), ("#1b2d4d", "#a9c6ff")),
    "BLOQUEADOR": ("Bloqueador", ("#dcf2e5", "#125f37"), ("#163626", "#8fdcb0")),
}
ORIGENS = {"com.android.vending": "Play Store", "com.sec.android.app.samsungapps": "Galaxy Store",
           "com.google.android.packageinstaller": "Arquivo APK", "null": "Origem desconhecida",
           "com.samsung.android.app.omcagent": "Operadora", "fábrica": "De fábrica",
           "org.fdroid.fdroid": "F-Droid", "org.fdroid.basic": "F-Droid", "com.huawei.appmarket": "AppGallery",
           "com.xiaomi.mipicks": "GetApps", "com.xiaomi.market": "GetApps", "com.amazon.venezia": "Amazon Appstore",
           "com.heytap.market": "App Market", "com.vivo.appstore": "V-Appstore"}


def tema_escuro(app):
    return app.styleHints().colorScheme() == Qt.ColorScheme.Dark


def marca_svg():
    """O Qt só aceita imagem de arquivo na folha de estilo: grava o "visto" da caixa marcada."""
    os.makedirs(nucleo.PASTA, exist_ok=True)
    caminho = os.path.join(nucleo.PASTA, "visto.svg")
    with open(caminho, "w", encoding="utf-8") as f:
        f.write('<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18"><path d="M4 9.5l3.2 3.2L14 6" '
                'fill="none" stroke="white" stroke-width="2.4" stroke-linecap="round"/></svg>')
    return caminho.replace("\\", "/")


def folha(c):
    visto = marca_svg()
    return f"""
    QWidget {{ color: {c['texto']}; font-size: 10.5pt; }}
    QMainWindow, QDialog, #pagina, QScrollArea, #lista {{ background: {c['fundo']}; }}
    QScrollArea {{ border: none; }}
    #cartao, #heroi {{ background: {c['cartao']}; border: 1px solid {c['borda']}; border-radius: 14px; }}
    #barra {{ background: {c['cartao']}; border: 1px solid {c['destaque']}; border-radius: 14px; }}
    #titulo {{ font-size: 18pt; font-weight: 600; }}
    #nome {{ font-size: 11.5pt; font-weight: 600; }}
    #apagado {{ color: {c['apagado']}; }}
    #aviso {{ background: {c['aviso']}; color: {c['aviso_texto']}; border-radius: 10px; padding: 10px 14px; }}
    QPushButton {{ background: {c['suave']}; border: 2px solid transparent; border-radius: 9px; padding: 7px 14px; }}
    QPushButton:hover {{ border-color: {c['borda']}; }}
    QPushButton:focus {{ border-color: {c['destaque']}; }}
    QPushButton:disabled {{ color: {c['apagado']}; }}
    QPushButton#primario {{ background: {c['destaque']}; color: {c['destaque_texto']}; font-weight: 600; }}
    QPushButton#perigo {{ background: {c['perigo']}; color: white; font-weight: 600; }}
    QPushButton#perigo:hover {{ background: {c['perigo_sobre']}; }}
    QPushButton#perigo:focus {{ border-color: {c['texto']}; }}
    QPushButton#grande {{ background: {c['perigo']}; color: white; font-size: 13pt; font-weight: 600;
                          padding: 14px 24px; border-radius: 12px; }}
    QPushButton#grande:hover {{ background: {c['perigo_sobre']}; }}
    QPushButton#grande:focus {{ border-color: {c['texto']}; }}
    QPushButton#grande:disabled {{ background: {c['suave']}; color: {c['apagado']}; }}
    QPushButton#aba {{ background: transparent; color: {c['apagado']}; font-weight: 600; }}
    QPushButton#aba:checked {{ background: {c['suave']}; color: {c['texto']}; }}
    QPushButton#link {{ background: transparent; color: {c['destaque']}; padding: 4px 8px; }}
    QCheckBox {{ spacing: 8px; }}
    QCheckBox::indicator {{ width: 18px; height: 18px; border: 2px solid {c['apagado']}; border-radius: 6px; }}
    QCheckBox::indicator:focus {{ border-color: {c['destaque']}; }}
    QCheckBox::indicator:checked {{ background: #2563eb; border-color: #2563eb; image: url("{visto}"); }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
    QScrollBar::handle:vertical {{ background: {c['borda']}; border-radius: 5px; min-height: 40px; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
    QProgressBar {{ background: {c['suave']}; border: none; border-radius: 3px; }}
    QProgressBar::chunk {{ background: {c['destaque']}; border-radius: 3px; }}
    QMenu {{ background: {c['cartao']}; border: 1px solid {c['borda']}; padding: 6px; }}
    QMenu::item {{ padding: 7px 22px; border-radius: 6px; }}
    QMenu::item:selected {{ background: {c['suave']}; }}
    QPlainTextEdit {{ background: {c['cartao']}; border: 1px solid {c['borda']}; border-radius: 10px; padding: 8px; }}
    """


def paleta(c):
    """Cores para o que o Fusion desenha sozinho (caixas de marcar, setas, seleção de texto)."""
    p = QPalette()
    for papel, cor in (("Window", "fundo"), ("WindowText", "texto"), ("Base", "cartao"), ("Text", "texto"),
                       ("Button", "suave"), ("ButtonText", "texto"), ("Highlight", "destaque"),
                       ("HighlightedText", "destaque_texto")):
        p.setColor(getattr(QPalette, papel), QColor(c[cor]))
    return p


def rotulo(texto, nome=None, quebra=True):
    r = QLabel(texto)
    r.setTextFormat(Qt.PlainText)  # nomes de pacote e saídas do adb não são HTML
    r.setWordWrap(quebra)
    if nome:
        r.setObjectName(nome)
    return r


def botao(texto, funcao, nome=None):
    b = QPushButton(texto)
    if nome:
        b.setObjectName(nome)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda _=False: funcao())
    return b


def data_br(texto):
    try:
        return dt.datetime.strptime(texto, "%Y-%m-%d %H:%M").strftime("%d/%m/%Y")
    except ValueError:
        return texto


class Cartao(QFrame):
    """Um app: o nível e o motivo principal à vista; o resto em "Detalhes"."""

    def __init__(self, app, escuro, ao_marcar, ao_ver):
        super().__init__()
        self.app = app
        self.setObjectName("cartao")
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(16, 12, 16, 12)
        linha = QHBoxLayout()
        linha.setSpacing(12)
        self.marca = QCheckBox()
        self.marca.setAccessibleName(f"Selecionar {app['pacote']}")
        self.marca.toggled.connect(lambda _: ao_marcar())
        linha.addWidget(self.marca, 0, Qt.AlignTop)

        texto = QVBoxLayout()
        texto.setSpacing(2)
        texto.addWidget(rotulo(app["pacote"] + ("  (desativado)" if app["desativado"] else ""), "nome"))
        texto.addWidget(rotulo(app["motivos"][0] if app["motivos"] else "Nada de estranho."))
        origem = ORIGENS.get(app["loja"], app["loja"])
        texto.addWidget(rotulo(f"Instalado em {data_br(app['instalado'])}  ·  {origem}", "apagado"))
        linha.addLayout(texto, 1)

        nome, claro, noite = SELOS[app["nivel"]]
        fundo, cor = noite if escuro else claro
        selo = rotulo(nome, quebra=False)
        selo.setStyleSheet(f"background: {fundo}; color: {cor}; border-radius: 10px; padding: 4px 12px;"
                           " font-weight: 600;")
        lado = QVBoxLayout()
        lado.addWidget(selo, 0, Qt.AlignRight)
        self.abrir = botao("Detalhes", self.alternar, "link")
        lado.addWidget(self.abrir, 0, Qt.AlignRight)
        lado.addStretch()
        linha.addLayout(lado)
        coluna.addLayout(linha)

        self.mais = QWidget()
        detalhes = QVBoxLayout(self.mais)
        detalhes.setContentsMargins(32, 4, 0, 0)
        for motivo in app["motivos"][1:]:
            detalhes.addWidget(rotulo("•  " + motivo))
        ver = botao("Ver este app na tela do celular", lambda: ao_ver(app))
        detalhes.addWidget(ver, 0, Qt.AlignLeft)
        self.mais.hide()
        coluna.addWidget(self.mais)

    def alternar(self, abrir=None):
        abrir = self.mais.isHidden() if abrir is None else abrir
        self.mais.setVisible(abrir)
        self.abrir.setText("Ocultar" if abrir else "Detalhes")


class Janela(QMainWindow):
    terminou = Signal(object, object)  # (o que fazer depois, resultado ou erro); vem da thread de trabalho

    def __init__(self, autoteste=False, escuro=False):
        super().__init__()
        self.setWindowTitle("LimpaCelular")
        self.resize(940, 760)
        self.setMinimumSize(720, 560)
        self.autoteste, self.escuro = autoteste, escuro
        self.nome, self.apps, self.cartoes, self.ocupado, self.travaveis = "", [], {}, False, []
        self.terminou.connect(self._terminou)

        pagina = QWidget(objectName="pagina")
        coluna = QVBoxLayout(pagina)
        coluna.setContentsMargins(20, 16, 20, 16)
        coluna.setSpacing(12)

        topo = QHBoxLayout()
        topo.addWidget(rotulo("LimpaCelular", "nome", False))
        self.versao = rotulo(("v" if re.match(r"\d+\.", nucleo.VERSAO) else "") + nucleo.VERSAO, "apagado", False)
        topo.addWidget(self.versao)
        self.aparelho = rotulo("", "apagado", False)
        topo.addWidget(self.aparelho)
        topo.addStretch()
        topo.addWidget(self._travavel(botao("Quem está na tela?", self.quem)))
        menu = QMenu(self)
        menu.addAction("Como conectar o celular", lambda: self.avisar("Como conectar", nucleo.COMO_LIGAR))
        menu.addAction("Salvar relatório", self.salvar)
        mais = QPushButton("Mais")
        mais.setMenu(menu)
        topo.addWidget(mais)
        coluna.addLayout(topo)

        heroi = QFrame(objectName="heroi")
        h = QHBoxLayout(heroi)
        h.setContentsMargins(20, 20, 20, 20)
        h.setSpacing(16)
        self.icone = rotulo("", quebra=False)
        self.icone.setFixedSize(52, 52)
        self.icone.setAlignment(Qt.AlignCenter)
        h.addWidget(self.icone, 0, Qt.AlignTop)
        textos = QVBoxLayout()
        self.titulo, self.sub = rotulo("", "titulo"), rotulo("", "apagado")
        textos.addWidget(self.titulo)
        textos.addWidget(self.sub)
        botoes = QHBoxLayout()
        botoes.setContentsMargins(0, 10, 0, 0)
        self.grande = self._travavel(botao(nucleo.BOTAO_LIMPAR, self.limpar, "grande"))
        botoes.addWidget(self.grande)
        self.verificar = self._travavel(botao("Verificar celular", self.escanear))
        botoes.addWidget(self.verificar)
        botoes.addStretch()
        textos.addLayout(botoes)
        h.addLayout(textos, 1)
        coluna.addWidget(heroi)

        self.barra_trabalho = QProgressBar(maximum=0, textVisible=False)  # sem fim: indica que está trabalhando
        self.barra_trabalho.setFixedHeight(6)
        self.barra_trabalho.hide()
        coluna.addWidget(self.barra_trabalho)
        self.aviso = rotulo("", "aviso")
        self.aviso.hide()
        coluna.addWidget(self.aviso)

        abas = QHBoxLayout()
        self.aba_alertas = botao("Alertas", lambda: self.filtrar(False), "aba")
        self.aba_todos = botao("Todos os apps", lambda: self.filtrar(True), "aba")
        for b in (self.aba_alertas, self.aba_todos):
            b.setCheckable(True)
            abas.addWidget(b)
        abas.addStretch()
        self.aba_alertas.setChecked(True)
        self.abas = QWidget()
        self.abas.setLayout(abas)
        abas.setContentsMargins(0, 0, 0, 0)
        coluna.addWidget(self.abas)

        self.paginas = QStackedWidget()
        vazio = rotulo(nucleo.COMO_LIGAR, "apagado")
        vazio.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        vazio.setContentsMargins(8, 8, 8, 8)
        self.paginas.addWidget(vazio)
        self.rolagem = QScrollArea(widgetResizable=True)
        self.rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.paginas.addWidget(self.rolagem)
        coluna.addWidget(self.paginas, 1)

        self.acoes = QFrame(objectName="barra")  # só aparece com algo marcado
        a = QHBoxLayout(self.acoes)
        a.setContentsMargins(16, 8, 10, 8)
        self.contagem = rotulo("", "nome", False)
        a.addWidget(self.contagem)
        a.addStretch()
        outras = QMenu(self)
        for acao in ("remover", "reativar", "desbloquear", "desconfiar"):
            outras.addAction(nucleo.ACOES[acao], lambda acao=acao: self.agir(acao))
        botao_outras = QPushButton("Outras ações")
        botao_outras.setMenu(outras)
        a.addWidget(self._travavel(botao_outras))
        for acao, estilo in (("confiar", None), ("desativar", None), ("bloquear", "perigo")):
            a.addWidget(self._travavel(botao(nucleo.ACOES[acao], lambda acao=acao: self.agir(acao), estilo)))
        self.acoes.hide()
        coluna.addWidget(self.acoes)

        self.setCentralWidget(pagina)
        self.abas.hide()
        self.heroi("?", "Conecte o celular", "Ligue a depuração USB, conecte o cabo e verifique. "
                   "Nada é apagado sem a sua confirmação.", "#2158d6")

    def _travavel(self, b):
        self.travaveis.append(b)
        return b

    def heroi(self, sinal, titulo, sub, cor):
        self.icone.setText(sinal)
        self.icone.setStyleSheet(f"background: {cor}; color: white; border-radius: 26px; font-size: 20pt;"
                                 " font-weight: 700;")
        self.titulo.setText(titulo)
        self.sub.setText(sub)

    # ------------------------------------------------------------ diálogos

    def dialogo(self, titulo, texto, sim=None):
        """Aviso (só OK) ou confirmação; na confirmação o foco começa em "Cancelar"."""
        d = QDialog(self)
        d.setWindowTitle(titulo)
        d.setMinimumWidth(520)
        coluna = QVBoxLayout(d)
        coluna.setContentsMargins(20, 18, 20, 16)
        coluna.addWidget(rotulo(titulo, "nome"))
        corpo = QPlainTextEdit(texto, readOnly=True)  # rola quando a lista é grande
        corpo.setMinimumHeight(min(360, 60 + 22 * (texto.count("\n") + len(texto) // 60)))
        coluna.addWidget(corpo)
        linha = QHBoxLayout()
        linha.addStretch()
        if sim:
            cancelar = botao("Cancelar", d.reject)
            linha.addWidget(cancelar)
            linha.addWidget(botao(sim, d.accept, "perigo"))
            cancelar.setFocus()
        else:
            linha.addWidget(botao("OK", d.accept, "primario"))
        coluna.addLayout(linha)
        return d.exec() == QDialog.Accepted

    def avisar(self, titulo, texto):
        if self.autoteste:
            print(texto)
        else:
            self.dialogo(titulo, texto)

    # ------------------------------------------------------------ trabalho em segundo plano

    def em_segundo_plano(self, funcao, depois, mensagem):
        self.sub.setText(mensagem)
        self.ocupado = True
        self.barra_trabalho.show()
        for b in self.travaveis:
            b.setEnabled(False)

        def trabalho():
            try:
                self.terminou.emit(depois, funcao())
            except Exception as e:  # tudo que der errado vira mensagem na tela
                self.terminou.emit(None, e)
        threading.Thread(target=trabalho, daemon=True).start()

    def _terminou(self, depois, valor):
        self.ocupado = False
        self.barra_trabalho.hide()
        for b in self.travaveis:
            b.setEnabled(True)
        if depois:
            depois(valor)
        else:
            self.heroi("!", "Não deu certo", str(valor).split("\n")[0], "#8a5a00")
            self.avisar("Não deu certo", str(valor))

    # ------------------------------------------------------------ lista

    def mostrar(self, resultado):
        self.nome, self.apps = resultado
        self.aparelho.setText("·  " + self.nome.split(" [")[0])
        graves = len(nucleo.alvos_da_limpeza(self.apps))
        espioes = sum(a["nivel"] == "ESPIÃO" for a in self.apps)
        if espioes:
            self.heroi("!", "App de espionagem encontrado",
                       "Converse com o cliente antes de remover. O botão vermelho não mexe em espiões.", "#7b2aa3")
        elif graves:
            self.heroi("!", "1 app precisa de atenção" if graves == 1 else f"{graves} apps precisam de atenção",
                       "Veja os motivos abaixo, ou limpe tudo de uma vez.", "#c62828")
        else:
            self.heroi("✓", "Nenhum app suspeito",
                       "Nada no registro recente. Se ainda há anúncio, use “Quem está na tela?”.", "#1b7f4b")
        aviso = " [" in self.nome
        self.aviso.setText("Quase não há histórico de telas neste celular. Use o aparelho por um tempo, ou espere "
                           "o anúncio aparecer, e verifique de novo." if aviso else "")
        self.aviso.setVisible(aviso)
        self.abas.show()
        self.desenhar()

    def filtrar(self, todos):
        self.aba_todos.setChecked(todos)
        self.aba_alertas.setChecked(not todos)
        self.desenhar()

    def desenhar(self):
        marcados = {p for p, c in self.cartoes.items() if c.marca.isChecked()}
        alertas = nucleo.visiveis(self.apps, False)
        self.aba_alertas.setText(f"Alertas ({len(alertas)})")
        self.aba_todos.setText(f"Todos os apps ({len(self.apps)})")
        lista = QWidget(objectName="lista")
        coluna = QVBoxLayout(lista)
        coluna.setContentsMargins(0, 0, 4, 0)
        coluna.setSpacing(8)
        self.cartoes = {}
        for a in nucleo.visiveis(self.apps, self.aba_todos.isChecked()):
            cartao = Cartao(a, self.escuro, self.contar, lambda app: self.rodar("abrir", [app]))
            cartao.marca.setChecked(a["pacote"] in marcados)
            self.cartoes[a["pacote"]] = cartao
            coluna.addWidget(cartao)
        if not self.cartoes:
            coluna.addWidget(rotulo("Nenhum alerta. Abra “Todos os apps” para ver o resto.", "apagado"))
        coluna.addStretch()
        self.rolagem.setWidget(lista)
        self.paginas.setCurrentIndex(1)
        self.contar()

    def escolhidos(self):
        return [c.app for c in self.cartoes.values() if c.marca.isChecked()]

    def contar(self):
        n = len(self.escolhidos())
        self.contagem.setText("1 selecionado" if n == 1 else f"{n} selecionados")
        self.acoes.setVisible(n > 0)

    # ------------------------------------------------------------ ações

    def escanear(self, depois=None):
        if not nucleo.achar_adb():
            if self.autoteste or self.dialogo(
                    "Baixar o adb?", "Para falar com o celular falta o adb, uma ferramenta do Google.\n\n"
                    "O programa baixa sozinho do site oficial (precisa de internet só desta vez).\n\n"
                    "Ao baixar, você aceita os termos do Android SDK:\nhttps://developer.android.com/studio/terms",
                    "Baixar"):
                self.em_segundo_plano(nucleo.baixar_adb, lambda _: self.escanear(depois), "Baixando o adb...")
            return
        self.em_segundo_plano(nucleo.verificar, depois or self.mostrar, "Verificando... pode levar um minuto.")

    def limpar(self):
        def confirmar(resultado):
            self.mostrar(resultado)
            alvos = nucleo.alvos_da_limpeza(self.apps)
            if not alvos:
                self.avisar("Nada suspeito para limpar", self.titulo.text() + "\n" + self.sub.text())
            elif self.dialogo(nucleo.BOTAO_LIMPAR + "?", nucleo.confirmacao_limpeza(alvos), "Limpar"):
                self.rodar("limpar", alvos)
        self.escanear(confirmar)

    def agir(self, acao):
        escolhidos = self.escolhidos()
        if escolhidos and self.dialogo(nucleo.ACOES[acao] + "?", nucleo.confirmacao(acao, escolhidos),
                                       nucleo.ACOES[acao]):
            self.rodar(acao, escolhidos)

    def rodar(self, acao, escolhidos):
        anterior = self.sub.text()

        def depois(r):
            resultado, mensagem = r
            if resultado:
                self.cartoes = {}
                self.mostrar(resultado)
                self.avisar("LimpaCelular", mensagem)
            else:
                self.sub.setText(anterior)
                self.avisar("LimpaCelular", mensagem)
        self.em_segundo_plano(lambda: nucleo.executar(acao, escolhidos), depois, "Trabalhando...")

    def quem(self):
        anterior = self.sub.text()

        def mostrar_tela(r):
            pacote, mensagem = r
            self.sub.setText(anterior)
            if pacote in self.cartoes:
                cartao = self.cartoes[pacote]
                cartao.marca.setChecked(True)
                cartao.alternar(True)
                self.rolagem.ensureWidgetVisible(cartao)
            self.avisar("Quem está na tela?", mensagem)
        self.em_segundo_plano(lambda: (nucleo.aparelho(), nucleo.na_tela())[1], mostrar_tela, "Olhando a tela...")

    def salvar(self):
        if self.apps:
            self.avisar("Relatório", nucleo.salvar_relatorio(self.nome, self.apps))


def abrir(autoteste=False):
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationVersion(nucleo.VERSAO)
    app.setStyle("Fusion")  # mesma base nos dois sistemas; as cores vêm da folha acima
    escuro = tema_escuro(app)
    app.setPalette(paleta(TEMAS[escuro]))
    app.setStyleSheet(folha(TEMAS[escuro]))
    janela = Janela(autoteste, escuro)
    janela.show()
    janela.verificar.setFocus()
    if autoteste:  # verifica o celular, desenha a janela e fecha
        def fim():
            if janela.ocupado:
                QTimer.singleShot(500, fim)
                return
            primeiro = next(iter(janela.cartoes.values()), None)
            if primeiro:
                primeiro.marca.setChecked(True)
                primeiro.alternar(True)
            app.processEvents()
            QTimer.singleShot(300, terminar)

        def terminar():
            if os.environ.get("FOTO"):
                janela.grab().save(os.environ["FOTO"])
            print(f"autoteste qt: {len(janela.cartoes)} linhas; {janela.titulo.text()}", flush=True)
            app.quit()
        QTimer.singleShot(300, janela.escanear)
        QTimer.singleShot(1500, fim)
    app.exec()
