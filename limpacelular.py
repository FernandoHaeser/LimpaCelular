"""LimpaCelular: acha, remove e bloqueia adware em celulares Android usando o adb.

Uso: python3 limpacelular.py                    abre a janela (precisa do PySide6)
     python3 limpacelular.py --verificar [arq]  só o relatório, sem mudar nada no celular
"""
import sys

import nucleo


def main():
    if "--verificar" not in sys.argv:
        import janela_qt  # só aqui: o relatório não precisa do Qt
        janela_qt.abrir(autoteste="--autoteste" in sys.argv)
        return
    resto = sys.argv[sys.argv.index("--verificar") + 1:]
    try:
        saida = nucleo.relatorio(*nucleo.verificar())
    except nucleo.Erro as e:
        saida = str(e)
    if resto:
        with open(resto[0], "w", encoding="utf-8") as f:
            f.write(saida)
    else:
        print(saida)


if __name__ == "__main__":
    main()
