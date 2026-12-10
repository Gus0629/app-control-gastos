"""Dibuja el ícono de la app (cuadro azul con una gráfica de barras) en PNG, ICO e iconset de Mac.

Uso:  python empaquetado/icono.py      → empaquetado/build/icono.png, icono.ico y icono.iconset/
(En Mac, luego: iconutil -c icns empaquetado/build/icono.iconset)
"""
from pathlib import Path

from PIL import Image, ImageDraw

SALIDA = Path(__file__).resolve().parent / "build"


def dibujar(lado: int = 1024) -> Image.Image:
    img = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = lado * 0.06
    d.rounded_rectangle([m, m, lado - m, lado - m], radius=lado * 0.2, fill=(37, 125, 224, 255))
    base = lado * 0.74
    ancho = lado * 0.13
    for i, alto in enumerate((0.22, 0.36, 0.5)):
        x = lado * 0.25 + i * lado * 0.19
        d.rounded_rectangle([x, base - lado * alto, x + ancho, base], radius=lado * 0.03, fill=(255, 255, 255, 255))
    d.rounded_rectangle([lado * 0.2, base + lado * 0.03, lado * 0.8, base + lado * 0.07], radius=lado * 0.02,
                        fill=(255, 255, 255, 220))
    return img


def main():
    SALIDA.mkdir(parents=True, exist_ok=True)
    img = dibujar()
    img.save(SALIDA / "icono.png")
    img.save(SALIDA / "icono.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    iconset = SALIDA / "icono.iconset"
    iconset.mkdir(exist_ok=True)
    for lado in (16, 32, 128, 256, 512):
        img.resize((lado, lado), Image.LANCZOS).save(iconset / f"icon_{lado}x{lado}.png")
        img.resize((lado * 2, lado * 2), Image.LANCZOS).save(iconset / f"icon_{lado}x{lado}@2x.png")
    print(f"Ícono en {SALIDA}")


if __name__ == "__main__":
    main()
