"""Converte icone.svg para .ico ou .png (usado no GitHub Actions). Uso: python icone.py <saída>"""
import sys

from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

app = QGuiApplication(["icone", "-platform", "offscreen"])
imagem = QImage(256, 256, QImage.Format_ARGB32)
imagem.fill(0)
pintor = QPainter(imagem)
QSvgRenderer("icone.svg").render(pintor)
pintor.end()
if not imagem.save(sys.argv[1]):
    sys.exit(f"não consegui gravar {sys.argv[1]}")
