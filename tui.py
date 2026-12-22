"""Tela cheia no terminal (curses): o mesmo fluxo e as mesmas confirmações da janela, sem o Qt."""
import curses
import locale
import textwrap

import nucleo

TECLAS_ACAO = {"b": "bloquear", "r": "remover", "d": "desativar", "a": "reativar", "u": "desbloquear",
               "c": "confiar", "x": "desconfiar", "o": "abrir"}
ENTER = ("\n", "\r", curses.KEY_ENTER)
SIM, ESC = ("s", "S"), "\x1b"
CORES = {"ESPIÃO": 5, "PERIGOSO": 1, "SUSPEITO": 3, "CONFERIR": 3}
AJUDA = ["v verificar  L limpar tudo que for suspeito  ? quem está na tela  q sair",
         "espaço marcar  Enter detalhes  t alertas/todos  s relatório  h como conectar",
         "b remover e bloquear  r só remover  d desativar  a reativar  o ver no celular",
         "u desbloquear  c confiar  x deixar de confiar"]


class Tui:
    def __init__(self, tela):
        self.tela = tela
        self.nome, self.apps, self.marcados = "", [], set()
        self.todos, self.cursor, self.inicio = False, 0, 0
        self.status = "Ligue a depuração USB, conecte o cabo e aperte v. Nada é apagado sem a sua confirmação."

    # ------------------------------------------------------------ desenho

    def escrever(self, y, texto, atributo=0):
        altura, largura = self.tela.getmaxyx()
        if 0 <= y < altura:  # largura - 1: escrever na última célula dá erro no curses
            self.tela.addnstr(y, 0, texto, max(largura - 1, 0), atributo)

    def quebrar(self, texto):
        largura = max(self.tela.getmaxyx()[1] - 1, 10)
        return [l for p in texto.split("\n") for l in textwrap.wrap(p, largura) or [""]]

    def lista(self):
        return nucleo.visiveis(self.apps, self.todos)

    def desenhar(self):
        self.tela.erase()
        altura = self.tela.getmaxyx()[0]
        apps = self.lista()
        self.cursor = max(0, min(self.cursor, len(apps) - 1))
        cabecalho = self.quebrar(f"LimpaCelular {nucleo.VERSAO} - " +
                                 (nucleo.resumo(self.nome, self.apps) if self.apps else "conecte o celular"))
        rodape = self.quebrar(self.status)[:3] + [l for a in AJUDA for l in self.quebrar(a)]
        for y, linha in enumerate(cabecalho):
            self.escrever(y, linha, curses.A_BOLD)
        topo = len(cabecalho) + 1
        espaco = max(altura - topo - len(rodape) - 1, 1)
        self.inicio = max(min(self.inicio, self.cursor), self.cursor - espaco + 1)
        for i, a in enumerate(apps[self.inicio:self.inicio + espaco], self.inicio):
            marca = "x" if a["pacote"] in self.marcados else " "
            motivo = a["motivos"][0] if a["motivos"] else "Nada de estranho."
            desativado = " (desativado)" if a["desativado"] else ""
            atributo = curses.color_pair(CORES.get(a["nivel"], 0)) | (curses.A_REVERSE if i == self.cursor else 0)
            self.escrever(topo + i - self.inicio,
                          f"[{marca}] {a['nivel']:<11} {a['pacote']}{desativado}  {motivo}", atributo)
        if self.apps and not apps:
            self.escrever(topo, "Nenhum alerta. Aperte t para ver todos os apps.")
        for y, linha in enumerate(rodape, max(altura - len(rodape), topo + 1)):
            self.escrever(y, linha, curses.A_DIM)
        self.tela.refresh()

    def caixa(self, titulo, texto, sim=None):
        """Aviso ou confirmação em tela inteira, com rolagem. Só "s" confirma, e só depois de ver o fim do texto."""
        curses.flushinp()  # o que foi digitado antes de a pergunta aparecer não a responde
        inicio = 0
        while True:
            self.tela.erase()
            altura = self.tela.getmaxyx()[0]
            linhas = self.quebrar(texto)
            topo = len(self.quebrar(titulo)) + 1
            espaco = max(altura - topo - 2, 1)
            inicio = max(0, min(inicio, len(linhas) - espaco))
            # em tela minúscula o texto não aparece: não dá para confirmar
            fim = altura > topo + 2 and inicio + espaco >= len(linhas)
            for y, linha in enumerate(self.quebrar(titulo)):
                self.escrever(y, linha, curses.A_BOLD)
            for y, linha in enumerate(linhas[inicio:inicio + espaco], topo):
                self.escrever(y, linha)
            if not fim:
                opcoes = "↓ mostra o resto" + ("   Esc cancela" if sim else "")
            else:
                opcoes = f"s = {sim}   Esc/Enter = cancelar" if sim else "Enter volta"
            self.escrever(altura - 1, opcoes, curses.A_REVERSE)
            self.tela.refresh()
            tecla = self.tela.get_wch()
            if tecla in (curses.KEY_DOWN, "j"):
                inicio += 1
            elif tecla in (curses.KEY_UP, "k"):
                inicio -= 1
            elif tecla == curses.KEY_NPAGE or tecla == " ":
                inicio += espaco
            elif tecla == curses.KEY_PPAGE:
                inicio -= espaco
            elif sim and fim and tecla in SIM:
                return True
            elif tecla == ESC or tecla in ENTER or tecla == "q" or sim and tecla in ("n", "N"):
                return False

    # ------------------------------------------------------------ ações

    def trabalhar(self, funcao, mensagem):
        self.status = mensagem
        self.desenhar()
        try:
            return funcao()
        finally:
            curses.flushinp()

    def escanear(self):
        if not nucleo.achar_adb():
            if not self.caixa("Baixar o adb?", "Para falar com o celular falta o adb, uma ferramenta do Google.\n\n"
                              "O programa baixa sozinho do site oficial (precisa de internet só desta vez).\n\n"
                              "Ao baixar, você aceita os termos do Android SDK:\n"
                              "https://developer.android.com/studio/terms", "Baixar"):
                return False
            self.trabalhar(nucleo.baixar_adb, "Baixando o adb...")
        self.mostrar(self.trabalhar(nucleo.verificar, "Verificando... pode levar um minuto."))
        return True

    def mostrar(self, resultado):
        self.nome, self.apps = resultado
        self.marcados &= {a["pacote"] for a in self.apps}
        self.status = "Verificação concluída."

    def rodar(self, acao, apps):
        nova, mensagem = self.trabalhar(lambda: nucleo.executar(acao, apps), "Trabalhando...")
        if nova:
            self.marcados = set()
            self.mostrar(nova)
        self.caixa("LimpaCelular", mensagem)

    def limpar(self):
        if not self.escanear():  # como na janela: verifica de novo antes de perguntar
            return
        alvos = nucleo.alvos_da_limpeza(self.apps)
        if not alvos:
            self.caixa("Nada suspeito para limpar", nucleo.resumo(self.nome, self.apps))
        elif self.caixa(nucleo.BOTAO_LIMPAR + "?", nucleo.confirmacao_limpeza(alvos), "Limpar"):
            self.rodar("limpar", alvos)

    def agir(self, acao):
        apps = self.lista()
        # marcados fora da vista não entram; sem nada marcado, vale o app do cursor
        alvos = [a for a in apps if a["pacote"] in self.marcados] or apps[self.cursor:self.cursor + 1]
        if alvos and (acao == "abrir" or self.caixa(nucleo.ACOES[acao] + "?", nucleo.confirmacao(acao, alvos),
                                                     nucleo.ACOES[acao])):
            self.rodar(acao, alvos)

    def tecla(self, t):
        """Trata uma tecla da tela principal; False para sair."""
        apps = self.lista()
        atual = apps[self.cursor] if apps else None
        if t in ("q", "Q"):
            return False
        if t in (curses.KEY_DOWN, "j"):
            self.cursor += 1
        elif t in (curses.KEY_UP, "k"):
            self.cursor -= 1
        elif t == curses.KEY_NPAGE:
            self.cursor += 10
        elif t == curses.KEY_PPAGE:
            self.cursor -= 10
        elif t == " " and atual:
            self.marcados ^= {atual["pacote"]}
        elif t in ENTER and atual:
            self.caixa(f"{atual['nivel']}  {atual['pacote']}",
                       "\n".join(f"- {m}" for m in atual["motivos"]) or "Nada de estranho.")
        elif t == "t":
            self.todos, self.cursor = not self.todos, 0
        elif t == "v":
            self.escanear()
        elif t == "L":
            self.limpar()
        elif t == "?":
            pacote, mensagem = self.trabalhar(lambda: (nucleo.aparelho(), nucleo.na_tela())[1], "Olhando a tela...")
            for i, a in enumerate(apps):
                if a["pacote"] == pacote:
                    self.cursor = i
                    self.marcados.add(pacote)
            self.status = ""
            self.caixa("Quem está na tela?", mensagem)
        elif t == "s" and self.apps:
            self.caixa("Relatório", nucleo.salvar_relatorio(self.nome, self.apps))
        elif t == "h":
            self.caixa("Como conectar", nucleo.COMO_LIGAR)
        elif t in TECLAS_ACAO:
            self.agir(TECLAS_ACAO[t])
        return True

    def rodar_tudo(self):
        while True:
            self.desenhar()
            try:
                if not self.tecla(self.tela.get_wch()):
                    return
            except KeyboardInterrupt:
                return
            except Exception as e:  # tudo que der errado vira mensagem na tela
                self.status = "Não deu certo."
                self.caixa("Não deu certo", str(e) or type(e).__name__)


def _principal(tela):
    if hasattr(curses, "set_escdelay"):  # o windows-curses não tem
        curses.set_escdelay(25)  # o padrão segura o Esc por 1 s
    try:
        curses.curs_set(0)
        curses.use_default_colors()
        for par, cor in ((1, curses.COLOR_RED), (3, curses.COLOR_YELLOW), (5, curses.COLOR_MAGENTA)):
            curses.init_pair(par, cor, -1)
    except curses.error:  # terminal sem cor ou sem cursor invisível: o nível está escrito
        pass
    Tui(tela).rodar_tudo()


def abrir():
    locale.setlocale(locale.LC_ALL, "")  # sem isso os acentos saem trocados
    curses.wrapper(_principal)
