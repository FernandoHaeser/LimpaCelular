# PyInstaller (Linux): Python + Qt + adb
a = Analysis(["limpacelular.py"], datas=[("build/linux/platform-tools", "platform-tools")], excludes=["tkinter"])
a.binaries = [b for b in a.binaries if not b[0].startswith("libfontconfig")]  # usa a do sistema
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="limpacelular", console=True)
COLLECT(exe, a.binaries, a.datas, name="limpacelular")
