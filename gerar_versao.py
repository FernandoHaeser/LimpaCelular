"""Grava a versão do build em _versao.py (o app lê) e build/versao_win.txt (propriedades do .exe).

Uso: python3 gerar_versao.py [tag]   sem tag: VERSAO_TAG do ambiente, senão `git describe`.
"""
import os
import re
import subprocess
import sys


def normalizar(tag):
    """"v1.2.3" -> ("1.2.3", (1, 2, 3, 0)). Recusa o que não pareça uma versão."""
    texto = re.sub(r"^[vV](?=\d)", "", tag.strip())
    if not re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z.+_-]{0,60}", texto):
        sys.exit(f"versão inválida: {tag!r}")
    partes = re.match(r"\d+(\.\d+){0,3}(?![0-9A-Za-z])", texto)
    numeros = [min(int(n), 65535) for n in partes.group().split(".")] if partes else []
    return texto, tuple(numeros + [0] * (4 - len(numeros)))


def do_git():
    try:
        return subprocess.run(["git", "describe", "--tags", "--always", "--dirty"], capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "dev"


if __name__ == "__main__":
    versao, numeros = normalizar((sys.argv[1:] or [""])[0] or os.environ.get("VERSAO_TAG") or do_git())
    with open("_versao.py", "w", encoding="utf-8") as f:
        f.write(f"VERSAO = {versao!r}\n")
    os.makedirs("build", exist_ok=True)
    campos = {"ProductName": "LimpaCelular", "FileDescription": "LimpaCelular", "FileVersion": versao,
              "ProductVersion": versao, "OriginalFilename": "LimpaCelular.exe", "LegalCopyright": "MIT"}
    textos = ", ".join(f"StringStruct({k!r}, {v!r})" for k, v in campos.items())
    with open(os.path.join("build", "versao_win.txt"), "w", encoding="utf-8") as f:
        f.write(f"VSVersionInfo(ffi=FixedFileInfo(filevers={numeros}, prodvers={numeros}), kids=["
                f"StringFileInfo([StringTable('040904B0', [{textos}])]), "
                "VarFileInfo([VarStruct('Translation', [1033, 1200])])])\n")
    print(versao)
