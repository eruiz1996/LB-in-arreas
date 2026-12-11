# -*- coding: utf-8 -*-
"""Recursos de marca ERS para la interfaz Tk."""

import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

PETROLEO = (15, 61, 62)


def carpeta_assets():
    """Ubicación de assets/, también dentro de un ejecutable PyInstaller."""
    base = getattr(sys, "_MEIPASS", None)
    raiz = Path(base) if base else Path(__file__).resolve().parent
    return raiz / "assets"


def _recortar(im, fondo):
    """Elimina el margen sobrante alrededor del contenido del logo."""
    if im.mode == "RGBA":
        caja = im.getchannel("A").getbbox()
    else:
        dif = ImageChops.difference(im.convert("RGB"), Image.new("RGB", im.size, fondo))
        caja = dif.getbbox()
    return im.crop(caja) if caja else im


def _logo_recortado():
    """Logo oscuro sin margen, con o sin transparencia."""
    im = Image.open(carpeta_assets() / "logo_ers_dark.png")
    if im.mode != "RGBA":
        im = im.convert("RGB")
    return _recortar(im, PETROLEO)


def _sobre_petroleo(im):
    """Aplana el logo sobre el petróleo de la barra."""
    lienzo = Image.new("RGBA", im.size, PETROLEO + (255,))
    lienzo.alpha_composite(im.convert("RGBA"))
    return lienzo.convert("RGB")


def imagen_logo(alto):
    """Logo ERS (letras blancas sobre petróleo) ajustado a la altura dada."""
    im = _sobre_petroleo(_logo_recortado())
    margen = max(2, round(im.height * 0.08))
    lienzo = Image.new("RGB", (im.width + 2 * margen, im.height + 2 * margen), PETROLEO)
    lienzo.paste(im, (margen, margen))
    ancho = max(1, round(lienzo.width * alto / lienzo.height))
    return lienzo.resize((ancho, alto), Image.LANCZOS)


def imagen_icono(lado=256, radio=0.22):
    """Icono cuadrado con el monograma ERS sobre una placa petróleo."""
    im = _logo_recortado().convert("RGBA")
    ancho = round(lado * 0.82)
    alto = max(1, round(im.height * ancho / im.width))

    escala = 4  # dibuja en grande y reduce para suavizar las esquinas
    n = lado * escala
    ancho_g, alto_g = ancho * escala, alto * escala
    mono = im.resize((ancho_g, alto_g), Image.LANCZOS)
    icono = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    ImageDraw.Draw(icono).rounded_rectangle(
        (0, 0, n - 1, n - 1), radius=round(n * radio), fill=PETROLEO + (255,)
    )
    icono.alpha_composite(mono, ((n - ancho_g) // 2, (n - alto_g) // 2))
    return icono.resize((lado, lado), Image.LANCZOS)
