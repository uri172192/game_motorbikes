"""Story del pilot del dia: vídeo vertical on els elements apareixen un darrere l'altre.

Es dibuixa cada fotograma amb Pillow i ffmpeg el converteix a MP4 (H.264 + àudio
en silenci), el format que demana Instagram per a les stories.
L'últim fotograma també serveix com a story en imatge fixa si el vídeo falla.
"""
import shutil
import subprocess

from PIL import Image

import estil

AMPLADA, ALCADA = 1080, 1920
FPS = 30
DURADA = 9.0  # segons

# Instagram tapa uns 250 px a dalt i a baix (perfil i caixa de resposta):
# tot el contingut queda dins la zona segura.
ZONA_FOTO = (50, 545, AMPLADA - 50, 1205)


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
    """Una capa centrada a y_centre que apareix entre t0 i t1 amb un efecte."""

    def __init__(self, capa, y_centre, t0, t1, efecte="puja"):
        self.capa = capa
        self.x = (AMPLADA - capa.width) // 2
        self.y = int(y_centre - capa.height / 2)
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
        elif self.efecte in ("zoom", "pop"):
            escala = 0.55 + 0.45 * _ease_out_back(p)
            if self.efecte == "zoom":
                # després d'entrar, la foto s'acosta molt lentament (efecte Ken Burns)
                escala *= 1 + 0.03 * _pas(t, self.t1, DURADA)
            w, h = max(1, int(capa.width * escala)), max(1, int(capa.height * escala))
            capa = capa.resize((w, h), Image.BILINEAR)
            x = self.x + (self.capa.width - w) // 2
            y = self.y + (self.capa.height - h) // 2
        alfa = _ease_out_cubic(p) if self.efecte != "esquerra" else 1.0
        if alfa < 1:
            capa = capa.copy()
            capa.putalpha(capa.getchannel("A").point(lambda a: int(a * alfa)))
        llenç.alpha_composite(capa, (x, y))


def _escena(foto, dia, game_url):
    """Llista d'elements, en l'ordre en què apareixen."""
    x0, y0, x1, y1 = ZONA_FOTO
    e = [
        Element(estil.capa_placa(AMPLADA - 80, 200, "PILOT DEL DIA", "RIDER OF THE DAY"), 350, 0.2, 0.8, "esquerra"),
        Element(estil.capa_text(dia.strftime("%d/%m/%Y"), estil.text(38), estil.NEGRE), 495, 0.9, 1.3),
        Element(estil.capa_foto(foto, x1 - x0, y1 - y0), (y0 + y1) / 2, 1.2, 2.0, "zoom"),
        Element(estil.capa_text("SAPS QUI ÉS?", estil.titol(92), estil.NEGRE), 1290, 2.3, 2.8, "pop"),
        Element(estil.capa_text("WHO IS IT?", estil.text(72), estil.VERMELL), 1385, 2.7, 3.2),
        Element(estil.capa_text("Respon al post del perfil!", estil.text(42, False), estil.NEGRE), 1460, 3.5, 4.0),
        Element(estil.capa_text("Answer on our latest post!", estil.text(42, False), estil.NEGRE), 1508, 3.8, 4.3),
    ]
    if game_url:
        url = game_url.replace("https://", "").rstrip("/")
        e.append(Element(estil.capa_pastilla(840, 80, f"JUGA · PLAY   {url}"), 1600, 4.6, 5.2, "pop"))
    return e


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
    return _fotograma(estil.fons((AMPLADA, ALCADA)), _escena(foto, dia, game_url), DURADA)


def codifica_mp4(fotogrames, cami_mp4, fps, cami_so=None):
    """Converteix imatges RGB de 1080x1920 en un MP4 amb el format que demana Instagram.

    Sense cami_so, la pista d'àudio va en silenci.
    """
    if not shutil.which("ffmpeg"):
        raise RuntimeError("No hi ha ffmpeg instal·lat")
    if cami_so:
        so = ["-i", str(cami_so)]
    else:
        so = ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
    ordre = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{AMPLADA}x{ALCADA}", "-r", str(fps),
        "-i", "-",
        *so,
        "-shortest",
        "-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-preset", "medium", "-crf", "20", "-g", str(fps), "-bf", "0",
        "-c:a", "aac", "-b:a", "128k", "-ac", "2",
        "-movflags", "+faststart",
        str(cami_mp4),
    ]
    proces = subprocess.Popen(ordre, stdin=subprocess.PIPE)
    try:
        for fotograma in fotogrames:
            proces.stdin.write(fotograma.tobytes())
    finally:
        proces.stdin.close()
        codi = proces.wait()
    if codi != 0:
        raise RuntimeError("ffmpeg ha fallat generant el vídeo")


def generar_story_video(foto, dia, cami_mp4, game_url=None):
    fons = estil.fons((AMPLADA, ALCADA))
    elements = _escena(foto, dia, game_url)
    codifica_mp4((_fotograma(fons, elements, i / FPS) for i in range(int(DURADA * FPS))), cami_mp4, FPS)
