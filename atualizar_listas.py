"""Gera listas.py com os pacotes de espionagem de AssoEchap/stalkerware-indicators (CC-BY 4.0).

Uso: python3 atualizar_listas.py   (precisa de PyYAML; só quem gera o programa precisa rodar)
"""
import datetime as dt
import re
import urllib.request

import yaml

ORIGEM = "https://raw.githubusercontent.com/AssoEchap/stalkerware-indicators/master/ioc.yaml"

with urllib.request.urlopen(ORIGEM, timeout=60) as r:
    itens = yaml.safe_load(r.read())
pacotes = {p: str(i["name"]) for i in itens if i.get("type") == "stalkerware" for p in i.get("packages", [])
           if re.fullmatch(r"[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)+", str(p))}
assert len(pacotes) > 100, "lista pequena demais; o formato mudou?"

with open("listas.py", "w", encoding="utf-8") as f:
    f.write(f'"""Gerado por atualizar_listas.py em {dt.date.today():%d/%m/%Y}; não edite.\n\n'
            "Fonte: https://github.com/AssoEchap/stalkerware-indicators (Echap), licença CC-BY 4.0\n"
            'https://creativecommons.org/licenses/by/4.0/ . Só nomes de pacote e de produto foram extraídos."""\n\n')
    f.write("ESPIOES = {\n" + "".join(f"    {p!r}: {n!r},\n" for p, n in sorted(pacotes.items())) + "}\n")
print(len(pacotes), "pacotes de espionagem")
