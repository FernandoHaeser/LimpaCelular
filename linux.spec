# PyInstaller (Linux): Python + Qt (o adb é baixado no primeiro uso)
a = Analysis(["limpacelular.py"], excludes=["tkinter"])
a.binaries = [b for b in a.binaries if not b[0].startswith("libfontconfig")]  # usa a do sistema
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="limpacelular", console=True)
COLLECT(exe, a.binaries, a.datas, name="limpacelular")
