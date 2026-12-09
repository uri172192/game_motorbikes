"""Estil gràfic "dorsal": fons groc amb ratlles, caixes negres arrodonides,
títols amb Bungee i textos amb Rajdhani (totes dues fonts gratuïtes, llicència OFL).
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

FONTS = Path(__file__).parent / "fonts"

GROC = (255, 208, 0)
GROC_FOSC = (240, 190, 0)
NEGRE = (0, 0, 0)
BLANC = (255, 255, 255)
VERMELL = (180, 20, 20)


def titol(mida):
    return ImageFont.truetype(str(FONTS / "Bungee-Regular.ttf"), mida)


def text(mida, negreta=True):
    nom = "Rajdhani-Bold.ttf" if negreta else "Rajdhani-SemiBold.ttf"
    return ImageFont.truetype(str(FONTS / nom), mida)


def fons(mida):
    """Fons groc amb ratlles diagonals suaus."""
    w, h = mida
    img = Image.new("RGBA", mida, GROC + (255,))
    d = ImageDraw.Draw(img)
    for k in range(-h, w, 70):
        d.line([(k, h), (k + h, 0)], fill=GROC_FOSC, width=22)
    return img


def capa_text(cadena, font, color):
    """Text sobre una capa transparent ajustada a la seva mida."""
    caixa = font.getbbox(cadena)
    capa = Image.new("RGBA", (caixa[2] - caixa[0] + 8, caixa[3] - caixa[1] + 8), (0, 0, 0, 0))
    ImageDraw.Draw(capa).text((4 - caixa[0], 4 - caixa[1]), cadena, font=font, fill=color)
    return capa


def capa_placa(amplada, alcada, linia1, linia2, mida1=88, mida2=46):
    """Caixa negra arrodonida amb el títol en groc i el subtítol en blanc."""
    capa = Image.new("RGBA", (amplada, alcada), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    d.rounded_rectangle((0, 0, amplada - 1, alcada - 1), radius=40, fill=NEGRE)
    d.text((amplada // 2, int(alcada * 0.42)), linia1, font=titol(mida1), fill=GROC, anchor="mm")
    d.text((amplada // 2, int(alcada * 0.80)), linia2, font=text(mida2), fill=BLANC, anchor="mm")
    return capa


def capa_pastilla(amplada, alcada, cadena, mida=42):
    capa = Image.new("RGBA", (amplada, alcada), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    d.rounded_rectangle((0, 0, amplada - 1, alcada - 1), radius=alcada // 2, fill=NEGRE)
    d.text((amplada // 2, alcada // 2), cadena, font=text(mida), fill=GROC, anchor="mm")
    return capa


def capa_foto(foto, amplada_max, alcada_max, vora=12, radi=36):
    """La foto amb les cantonades arrodonides i un marc negre."""
    c = ImageOps.contain(foto, (amplada_max - 2 * vora, alcada_max - 2 * vora), Image.LANCZOS)
    capa = Image.new("RGBA", (c.width + 2 * vora, c.height + 2 * vora), (0, 0, 0, 0))
    ImageDraw.Draw(capa).rounded_rectangle((0, 0, capa.width - 1, capa.height - 1), radius=radi, fill=NEGRE)
    mascara = Image.new("L", c.size, 0)
    ImageDraw.Draw(mascara).rounded_rectangle((0, 0, c.width - 1, c.height - 1), radius=radi - vora, fill=255)
    capa.paste(c.convert("RGB"), (vora, vora), mascara)
    return capa


def centra(llenç, capa, y_centre):
    llenç.alpha_composite(capa, ((llenç.width - capa.width) // 2, int(y_centre - capa.height / 2)))
