"""Story del pilot del dia: vídeo vertical on els elements apareixen un darrere l'altre.

Es dibuixa cada fotograma amb Pillow i ffmpeg el converteix a MP4 (H.264 + àudio
en silenci), el format que demana Instagram per a les stories.
L'últim fotograma també serveix com a story en imatge fixa si el vídeo falla.
"""
import shutil
import subprocess

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

AMPLADA, ALCADA = 1080, 1920
FPS = 30
DURADA = 9.0  # segons

VERMELL = (225, 30, 40)
BLANC = (255, 255, 255)
GROC = (255, 205, 60)
GRIS = (215, 215, 215)

# Instagram tapa uns 250 px a dalt i a baix (perfil i caixa de resposta):
# tot el contingut queda dins la zona segura.
ZONA_FOTO = (40, 545, AMPLADA - 40, 1195)


def _font(mida, negreta=True):
    noms = (
        ["DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
        if negreta
        else ["DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    )
    for nom in noms:
        try:
            return ImageFont.truetype(nom, mida)
        except OSError:
            continue
    return ImageFont.load_default(size=mida)


def _capa_text(text, font, color=BLANC, ombra=True):
    """Text sobre una capa transparent, amb una ombra suau perquè es llegeixi bé."""
    caixa = font.getbbox(text)
    w, h = caixa[2] - caixa[0] + 16, caixa[3] - caixa[1] + 16
    capa = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    if ombra:
        d.text((8 - caixa[0] + 3, 8 - caixa[1] + 3), text, font=font, fill=(0, 0, 0, 160))
    d.text((8 - caixa[0], 8 - caixa[1]), text, font=font, fill=color)
    return capa


# Corbes d'animació
def _pas(t, t0, t1):
    if t1 <= t0:
        return 1.0 if t >= t0 else 0.0
    return max(0.0, min(1.0, (t - t0) / (t1 - t0)))


def _ease_out_cubic(p):
    return 1 - (1 - p) ** 3


def _ease_out_back(p, s=1.6):
    p -= 1
    return 1 + (s + 1) * p ** 3 + s * p ** 2


class Element:
    """Una capa que apareix entre t0 i t1 amb un efecte."""

    def __init__(self, capa, y, t0, t1, efecte="puja", x=None):
        self.capa = capa
        self.x = (AMPLADA - capa.width) // 2 if x is None else x
        self.y = y
        self.t0, self.t1 = t0, t1
        self.efecte = efecte

    def dibuixa(self, llenç, t):
        p = _pas(t, self.t0, self.t1)
        if p <= 0:
            return
        capa, x, y = self.capa, self.x, self.y
        if self.efecte == "puja":
            y += int(70 * (1 - _ease_out_cubic(p)))
        elif self.efecte == "esquerra":
            x -= int(AMPLADA * (1 - _ease_out_cubic(p)))
        elif self.efecte == "zoom":
            # entra amb rebot i després s'acosta molt lentament (efecte Ken Burns)
            escala = 0.55 + 0.45 * _ease_out_back(p)
            escala *= 1 + 0.04 * _pas(t, self.t1, DURADA)
            w, h = max(1, int(capa.width * escala)), max(1, int(capa.height * escala))
            capa = capa.resize((w, h), Image.BILINEAR)
            x = self.x + (self.capa.width - w) // 2
            y = self.y + (self.capa.height - h) // 2
        alfa = _ease_out_cubic(p) if self.efecte != "esquerra" else 1.0
        if alfa < 1:
            capa = capa.copy()
            capa.putalpha(capa.getchannel("A").point(lambda a: int(a * alfa)))
        llenç.alpha_composite(capa, (x, y))


def _fons(foto):
    fons = ImageOps.fit(foto, (AMPLADA, ALCADA), Image.LANCZOS)
    fons = fons.filter(ImageFilter.GaussianBlur(40))
    fons = ImageEnhance.Brightness(fons).enhance(0.4)
    return fons.convert("RGBA")


def _escena(foto, dia, game_url):
    """Llista d'elements, en l'ordre en què apareixen."""
    elements = []

    banda = Image.new("RGBA", (AMPLADA, 220), VERMELL + (255,))
    elements.append(Element(banda, 250, 0.2, 0.8, "esquerra", x=0))
    elements.append(Element(_capa_text("PILOT DEL DIA", _font(96), ombra=False), 268, 0.6, 1.0))
    elements.append(Element(_capa_text("RIDER OF THE DAY", _font(46, False), ombra=False), 388, 0.8, 1.2))
    elements.append(Element(_capa_text(dia.strftime("%d/%m/%Y"), _font(34, False), GRIS), 490, 1.0, 1.4))

    x0, y0, x1, y1 = ZONA_FOTO
    capa_foto = ImageOps.contain(foto, (x1 - x0, y1 - y0), Image.LANCZOS).convert("RGBA")
    marc = Image.new("RGBA", (capa_foto.width + 12, capa_foto.height + 12), BLANC + (255,))
    marc.alpha_composite(capa_foto, (6, 6))
    elements.append(Element(
        marc, y0 + ((y1 - y0) - marc.height) // 2, 1.2, 2.0, "zoom",
        x=x0 + ((x1 - x0) - marc.width) // 2 - 6,
    ))

    elements.append(Element(_capa_text("Saps qui és?", _font(84)), 1235, 2.3, 2.8))
    elements.append(Element(_capa_text("Who is it?", _font(64), GROC), 1338, 2.7, 3.2))
    elements.append(Element(_capa_text("Respon al post del perfil!", _font(42, False)), 1435, 3.5, 4.0))
    elements.append(Element(_capa_text("Answer on our latest post!", _font(38, False), GRIS), 1490, 3.8, 4.3))
    if game_url:
        elements.append(Element(_capa_text("Juga cada dia  ·  Play every day", _font(38)), 1560, 4.6, 5.1))
        elements.append(Element(
            _capa_text(game_url.replace("https://", "").rstrip("/"), _font(36, False), GROC),
            1612, 4.9, 5.4,
        ))
    return elements


def _fotograma(fons, elements, t):
    llenç = fons.copy()
    # el fons apareix des del negre
    if t < 0.5:
        llenç = Image.blend(Image.new("RGBA", llenç.size, (0, 0, 0, 255)), llenç, _pas(t, 0, 0.5))
    for e in elements:
        e.dibuixa(llenç, t)
    return llenç.convert("RGB")


def generar_story_imatge(foto, dia, game_url=None):
    """L'últim fotograma de l'animació, com a imatge fixa."""
    return _fotograma(_fons(foto), _escena(foto, dia, game_url), DURADA)


def generar_story_video(foto, dia, cami_mp4, game_url=None):
    if not shutil.which("ffmpeg"):
        raise RuntimeError("No hi ha ffmpeg instal·lat")
    fons = _fons(foto)
    elements = _escena(foto, dia, game_url)
    ordre = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{AMPLADA}x{ALCADA}", "-r", str(FPS),
        "-i", "-",
        "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
        "-shortest",
        "-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-preset", "medium", "-crf", "20", "-g", str(FPS), "-bf", "0",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart",
        str(cami_mp4),
    ]
    proces = subprocess.Popen(ordre, stdin=subprocess.PIPE)
    try:
        for i in range(int(DURADA * FPS)):
            proces.stdin.write(_fotograma(fons, elements, i / FPS).tobytes())
    finally:
        proces.stdin.close()
    if proces.wait() != 0:
        raise RuntimeError("ffmpeg ha fallat generant la story")
