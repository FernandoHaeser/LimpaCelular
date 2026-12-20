"""Clica nos botões da janela com o núcleo simulado: confirmar tem de executar, cancelar não.

Uso: QT_QPA_PLATFORM=offscreen build/venv/bin/python teste_janela.py   (não precisa de celular)
"""
import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QDialog, QPushButton

import janela_qt
import nucleo


def app_falso(pacote, nivel, acao="bloquear"):
    return dict(pacote=pacote, nivel=nivel, motivos=["motivo"], instalado="2026-12-15 10:24", loja="null",
                fabrica=False, desativado=False, acao_auto=acao)


APPS = [app_falso("com.a.mau", "PERIGOSO"), app_falso("com.b.porta", "SUSPEITO"), app_falso("com.c.bom", "OK")]
chamadas = []
nucleo.achar_adb = lambda: "adb"
nucleo.verificar = lambda: ("aparelho de teste", APPS)
nucleo.executar = lambda acao, apps: (chamadas.append((acao, [a["pacote"] for a in apps])), (None, "ok"))[1]

qt = QApplication([])
janela = janela_qt.Janela()


def responder(texto_do_botao):
    """Clica de verdade no botão do próximo diálogo que abrir."""
    def clicar():
        d = QApplication.activeModalWidget()
        if not isinstance(d, QDialog):
            QTimer.singleShot(50, clicar)
            return
        next(b for b in d.findChildren(QPushButton) if b.text() == texto_do_botao).click()
    QTimer.singleShot(50, clicar)


def esperar():
    fim = time.time() + 5
    while time.time() < fim:
        qt.processEvents()
        time.sleep(0.02)
        if not janela.ocupado and QApplication.activeModalWidget() is None:
            qt.processEvents()
            if not janela.ocupado:
                return
    raise AssertionError("a janela não terminou")


def pausa():
    for _ in range(40):
        qt.processEvents()
        time.sleep(0.02)


# Botão vermelho, cancelando: nada acontece.
responder("Cancelar")
janela.limpar()
pausa(), esperar()
assert chamadas == [], chamadas

# Botão vermelho, confirmando: limpa só o perigoso e o suspeito.
responder("Limpar")
QTimer.singleShot(600, lambda: responder("OK"))
janela.limpar()
pausa(), pausa(), esperar()
assert chamadas == [("limpar", ["com.a.mau", "com.b.porta"])], chamadas

# Marcar um app e usar "Remover e bloquear".
chamadas.clear()
janela.mostrar(nucleo.verificar())
janela.cartoes["com.a.mau"].marca.setChecked(True)
assert janela.escolhidos()[0]["pacote"] == "com.a.mau"
responder(nucleo.ACOES["bloquear"])
QTimer.singleShot(600, lambda: responder("OK"))
janela.agir("bloquear")
pausa(), pausa(), esperar()
assert chamadas == [("bloquear", ["com.a.mau"])], chamadas
print("janela ok")

# Cada item do menu "Outras ações" chega ao núcleo com a ação certa.
from PySide6.QtWidgets import QMenu

menu = next(m for m in janela.findChildren(QMenu) if any(a.text() == nucleo.ACOES["remover"] for a in m.actions()))
for acao in ("remover", "reativar", "desbloquear", "desconfiar"):
    chamadas.clear()
    janela.mostrar(nucleo.verificar())
    janela.cartoes["com.a.mau"].marca.setChecked(True)
    responder(nucleo.ACOES[acao])
    QTimer.singleShot(600, lambda: responder("OK"))
    next(a for a in menu.actions() if a.text() == nucleo.ACOES[acao]).trigger()
    pausa(), pausa(), esperar()
    assert chamadas == [(acao, ["com.a.mau"])], (acao, chamadas)
print("menu ok")
