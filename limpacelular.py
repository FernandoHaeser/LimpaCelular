"""LimpaCelular: acha, remove e bloqueia adware em celulares Android usando o adb.

Uso: python3 limpacelular.py                  abre a janela (PySide6); sem ela, a tela cheia no terminal
     python3 limpacelular.py --tui            tela cheia no terminal (sempre)

Linha de comando (o executável LimpaCelular-cli, ou o python3 limpacelular.py, sem o PySide6):
  --verificar [arq]             relatório, sem mudar nada no celular
  --na-tela                     qual app está na tela agora
  --baixar-adb                  baixa o adb do Google
  --limpar [pacote...] [--sim]  o que foi pego abrindo anúncio, ou chegou junto com quem abriu
  --AÇÃO pacote... [--sim]      AÇÃO: bloquear, remover, desbloquear, desativar, reativar, confiar, desconfiar, abrir
  --ajuda                       este texto
Sem --sim, as ações perguntam antes no terminal; fora de um terminal, só mostram o que fariam.
"""
import sys

import nucleo


def perguntar(texto):
    try:
        return input(f"{texto}\n\nFazer agora? [s/N] ").strip().lower() in ("s", "sim")
    except (EOFError, KeyboardInterrupt):
        return False


def comando(args, pergunta=None):
    """Um comando da linha de comando; devolve o texto para mostrar."""
    sim = "--sim" in args
    cmd, *pacotes = [a for a in args if a != "--sim"] or [""]
    if cmd in ("--ajuda", "--help", "-h"):
        return __doc__
    if cmd == "--verificar":
        return nucleo.relatorio(*nucleo.verificar())
    if cmd == "--na-tela":
        nucleo.aparelho()
        return nucleo.na_tela()[1]
    if cmd == "--baixar-adb":
        nucleo.baixar_adb()
        return "adb baixado em " + nucleo.PASTA
    acao = cmd[2:]
    limpar = acao == "limpar"
    if not cmd.startswith("--") or not (limpar or acao in nucleo.ACOES and pacotes):
        raise nucleo.Erro(__doc__)
    visto = {}
    if limpar:  # pacote=ação, como a prévia mostra
        visto = {p: a for p, _, a in (x.partition("=") for x in pacotes)}
        pacotes = list(visto)
        if sim and not (visto and all(visto.values())):  # só age no que o usuário viu
            raise nucleo.Erro("Rode --limpar sem --sim e repita a linha que ele mostrar.")
    apps = nucleo.verificar()[1]
    por_nome = {a["pacote"]: a for a in (nucleo.alvos_da_limpeza(apps) if limpar else apps)}
    faltam = [p for p in pacotes if p not in por_nome]
    if faltam:
        raise nucleo.Erro("Fora da lista desta verificação: " + ", ".join(faltam))
    alvos = [por_nome[p] for p in pacotes or por_nome]
    if not alvos:
        return "Nada para limpar."
    if limpar and sim and any(a["acao_auto"] != visto[a["pacote"]] for a in alvos):
        raise nucleo.Erro("O celular mudou desde a prévia. Rode --limpar sem --sim e peça o OK de novo.")
    if not sim and acao != "abrir":
        texto = (nucleo.confirmacao_limpeza(alvos) if limpar else
                 f"{nucleo.ACOES[acao]}:\n{nucleo.confirmacao(acao, alvos)}")
        if not pergunta:
            nomes = " ".join(f"{a['pacote']}={a['acao_auto']}" if limpar else a["pacote"] for a in alvos)
            return f"{texto}\n\nNada foi feito. Depois do OK do usuário, rode:\n  {cmd} {nomes} --sim"
        if not pergunta(texto):
            return "Nada foi feito."
    nova, mensagem = nucleo.executar(acao, alvos)
    return f"{mensagem}\n\n{nucleo.relatorio(*nova)}" if nova else mensagem


def main():
    args = sys.argv[1:]
    terminal = sys.stdin and sys.stdout and sys.stdin.isatty() and sys.stdout.isatty()
    if args in ([], ["--autoteste"]):
        try:
            import janela_qt  # só aqui: a linha de comando não precisa do Qt
        except ImportError as e:  # o LimpaCelular-cli não leva o Qt
            if args or not terminal:
                sys.exit(f"{__doc__}\nSem a janela ({e}).")
            args = ["--tui"]
        else:
            janela_qt.abrir(autoteste=bool(args))
            return
    if args == ["--tui"]:
        try:
            import tui
        except ImportError as e:  # Python do Windows não traz o curses
            sys.exit(f"{__doc__}\nSem a tela cheia ({e}). No Windows: pip install windows-curses")
        if not terminal:
            sys.exit("--tui precisa de um terminal.")
        tui.abrir()
        return
    if sys.stdout:  # o .exe não tem console
        sys.stdout.reconfigure(encoding="utf-8")
    # --verificar aceita um arquivo de saída
    arquivo = args.pop(1) if args[0] == "--verificar" and len(args) > 1 else None
    codigo = 0
    try:
        saida = comando(args, perguntar if terminal else None)
    except nucleo.Erro as e:
        saida, codigo = str(e), 1
        if not nucleo.achar_adb() and args[0] != "--baixar-adb":
            saida += "\nBaixe o adb do Google com: --baixar-adb"
    if arquivo:
        with open(arquivo, "w", encoding="utf-8") as f:
            f.write(saida)
    else:
        print(saida)
    sys.exit(codigo)


if __name__ == "__main__":
    main()
