"""python teste_tui.py: a tela cheia com tela e núcleo falsos. Precisa do curses (no Windows: windows-curses)."""
import curses

import nucleo
import tui


class Tela:
    teclas, escrito, altura = [], [], 24

    def getmaxyx(self):
        return self.altura, 80

    def addnstr(self, y, x, texto, n, atributo=0):
        assert 0 <= y < self.altura and n < 80
        self.escrito.append(texto[:n])

    def get_wch(self):
        return self.teclas.pop(0)

    def erase(self):
        pass

    refresh = erase


app = {"pacote": "com.solto.tela", "nivel": "SUSPEITO", "acao_auto": "desativar", "fabrica": False, "loja": "null",
       "instalado": "2026-01-01 10:00", "desativado": False, "motivos": ["Veio de fora das lojas."]}
apps = [dict(app, pacote="com.espiao", nivel="ESPIÃO"), app]
feito = []
curses.flushinp = lambda: None
curses.color_pair = lambda n: 0
nucleo.achar_adb = lambda: "adb"
nucleo.verificar = lambda: ("celular", apps)
nucleo.executar = lambda acao, alvos: feito.append((acao, [a["pacote"] for a in alvos])) or (None, "Feito.")


def teclar(*teclas, altura=24):
    tela = Tela()
    tela.teclas, tela.escrito, tela.altura = list(teclas), [], altura
    t = tui.Tui(tela)
    t.rodar_tudo()
    assert not tela.teclas, tela.teclas
    return tela.escrito


# Enter, Esc e n cancelam; só "s" confirma.
for nao in ("\n", "\x1b", "n"):
    teclar("L", nao, "q")
    teclar("v", "b", nao, "q")
assert feito == []
# Limpar não toca em espião; a ação manual vale para o marcado, senão para o app do cursor.
teclar("L", "s", "\n", "q")
teclar("v", "j", " ", "k", "d", "s", "\n", "q")
teclar("v", "r", "s", "\n", "q")
assert feito == [("limpar", ["com.solto.tela"]), ("desativar", ["com.solto.tela"]), ("remover", ["com.espiao"])], feito
# Texto maior que a tela: "s" não confirma antes de o fim aparecer.
feito.clear()
apps += [dict(app, pacote=f"com.mais.app{i}") for i in range(20)]
teclar("L", "s", "\x1b", "q", altura=12)
assert feito == []
teclar("L", *[curses.KEY_NPAGE] * 20, "s", "\n", "q", altura=12)
assert len(feito) == 1 and len(feito[0][1]) == 21, feito
# Erro vira mensagem e a tela continua; tela minúscula não quebra.


def falha():
    raise nucleo.Erro("Nenhum celular encontrado.")


nucleo.verificar = falha
assert any("Nenhum celular" in l for l in teclar("v", "\n", "q"))
teclar("t", "q", altura=3)
print("tela cheia ok")
