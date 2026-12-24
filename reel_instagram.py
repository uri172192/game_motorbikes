"""Reel del pilot del dia: la foto comença molt ampliada i es va obrint mentre
surten les pistes i un compte enrere. No diu mai el nom del pilot: la resposta
surt l'endemà al text del Reel següent.
"""
import re
import unicodedata
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import estil
from story_animada import _ease_out_back, _ease_out_cubic, _pas, codifica_mp4

AMPLADA, ALCADA = 1080, 1920
FPS = 30
DURADA = 10.0

# Moments de l'animació, en segons
T_PISTA_1 = 0.8
T_PISTA_2 = 3.4
T_COMPTE = 5.2    # comença el 3, 2, 1 (un número per segon)
T_FINAL = 8.2     # foto sencera i crida a comentar
PORTADA_MS = 9500  # fotograma que Instagram ensenya com a portada

# Instagram tapa la part de dalt, la de baix (text i botons) i, a la meitat
# inferior, la columna dreta amb les icones: els textos queden dins d'aquests límits.
Y_TITOL = 330
FOTO_MAX = (980, 720)
Y_FOTO = 830
Y_PISTES = 1225
AMPLADA_PISTES = 860

ZOOM_INICIAL = 3.4
ZOOM_COMPTE = 2.1
VORA, RADI = 12, 36
LLARG_PISTA = 130


# -----------------------
# Pistes
# -----------------------
def _normalitza(s):
    return unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower()


def _frases(bio):
    return [f.strip() for f in re.split(r'(?<=\.)\s+(?=[A-ZÀ-Ú"0-9])', bio) if f.strip()]


def pista_bio(nom, bio_ca, bio_en):
    """Frases de la bio que es poden ensenyar, en català i anglès, o None.

    Descarta les que porten el nom o el cognom del pilot (també el d'un familiar
    amb el mateix cognom) i les que parlen de la seva mort.
    """
    ca, en = _frases(bio_ca), _frases(bio_en)
    if len(ca) != len(en):
        return None
    paraules = [p for p in re.findall(r"[a-z]+", _normalitza(nom)) if len(p) > 2]
    tria_ca, tria_en = [], []
    for f_ca, f_en in zip(ca, en):
        totes = re.findall(r"[a-z]+", _normalitza(f"{f_ca} {f_en}"))
        if any(p in totes for p in paraules):
            continue
        if re.search(r"\b(mort|morir|died|killed|death)\b", _normalitza(f"{f_ca} {f_en}")):
            continue
        if tria_ca and len(" ".join(tria_ca + [f_ca])) > LLARG_PISTA:
            break
        tria_ca.append(f_ca)
        tria_en.append(f_en)
    return (" ".join(tria_ca), " ".join(tria_en)) if tria_ca else None


def pista_inicials(nom):
    """'Neil Hodgson' -> 'N _ _ _   H _ _ _ _ _ _'"""
    return "   ".join(
        " ".join([p[0].upper()] + ["_" if c.isalnum() else c for c in p[1:]]) for p in nom.split()
    )


# -----------------------
# Dibuix
# -----------------------
def _linies(cadena, font, amplada):
    linies, actual = [], ""
    for p in cadena.split():
        prova = f"{actual} {p}".strip()
        if actual and font.getlength(prova) > amplada:
            linies.append(actual)
            actual = p
        else:
            actual = prova
    return linies + [actual]


def _capa_pista(ca, en):
    """Caixa negra amb la pista en groc (català) i en blanc (anglès)."""
    marge, mida = 28, 54
    while True:
        f_ca, f_en = estil.text(mida), estil.text(mida - 8, False)
        l_ca = _linies(ca, f_ca, AMPLADA_PISTES - 2 * marge)
        l_en = _linies(en, f_en, AMPLADA_PISTES - 2 * marge)
        alt = 2 * marge + len(l_ca) * mida + 12 + len(l_en) * (mida - 6)
        if alt <= 270 or mida <= 26:
            break
        mida -= 2
    capa = Image.new("RGBA", (AMPLADA_PISTES, alt), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    d.rounded_rectangle((0, 0, AMPLADA_PISTES - 1, alt - 1), radius=32, fill=estil.NEGRE)
    y = marge + mida // 2
    for linia in l_ca:
        d.text((AMPLADA_PISTES // 2, y), linia, font=f_ca, fill=estil.GROC, anchor="mm")
        y += mida
    y += 8
    for linia in l_en:
        d.text((AMPLADA_PISTES // 2, y), linia, font=f_en, fill=estil.BLANC, anchor="mm")
        y += mida - 6
    return capa


def _capa_inicials(nom):
    cadena, mida = pista_inicials(nom), 60
    while estil.text(mida).getlength(cadena) > AMPLADA_PISTES and mida > 24:
        mida -= 2
    return estil.capa_text(cadena, estil.text(mida), estil.NEGRE)


def _capa_numero(n):
    capa = Image.new("RGBA", (260, 260), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    d.ellipse((0, 0, 259, 259), fill=estil.GROC, outline=estil.NEGRE, width=14)
    d.text((130, 130), str(n), font=estil.titol(150), fill=estil.NEGRE, anchor="mm")
    return capa


def _punt_interes(foto):
    """Punt (0-1, 0-1) amb més detall prop del centre: sol ser la moto o el pilot."""
    petita = foto.convert("L").resize((96, 64)).filter(ImageFilter.GaussianBlur(1))
    a = np.asarray(petita, dtype=float)
    detall = np.abs(np.gradient(a, axis=0)) + np.abs(np.gradient(a, axis=1))
    mapa = Image.fromarray((255 * detall / max(detall.max(), 1)).astype("uint8")).filter(ImageFilter.BoxBlur(9))
    y, x = np.mgrid[0:64, 0:96]
    pes = np.exp(-(((x - 47.5) / 24) ** 2 + ((y - 31.5) / 16) ** 2))
    fila, columna = np.unravel_index(np.argmax(np.asarray(mapa, dtype=float) * pes), pes.shape)
    return columna / 95, fila / 63


class _Foto:
    """La foto dins d'un marc fix, amb un zoom que es va obrint."""

    def __init__(self, foto):
        escala = min((FOTO_MAX[0] - 2 * VORA) / foto.width, (FOTO_MAX[1] - 2 * VORA) / foto.height)
        self.mida = (round(foto.width * escala), round(foto.height * escala))
        # Amb el doble de la mida final n'hi ha prou i cada fotograma va més ràpid.
        limit = (self.mida[0] * 2, self.mida[1] * 2)
        self.foto = foto.resize(limit, Image.LANCZOS) if foto.width > limit[0] else foto
        self.centre = _punt_interes(foto)
        w, h = self.mida
        self.marc = Image.new("RGBA", (w + 2 * VORA, h + 2 * VORA), (0, 0, 0, 0))
        ImageDraw.Draw(self.marc).rounded_rectangle(
            (0, 0, w + 2 * VORA - 1, h + 2 * VORA - 1), radius=RADI, fill=estil.NEGRE)
        self.mascara = Image.new("L", self.mida, 0)
        ImageDraw.Draw(self.mascara).rounded_rectangle((0, 0, w - 1, h - 1), radius=RADI - VORA, fill=255)
        self.x = (AMPLADA - w) // 2
        self.y = Y_FOTO - h // 2

    def _zoom(self, t):
        if t < T_COMPTE:
            return ZOOM_INICIAL + (ZOOM_COMPTE - ZOOM_INICIAL) * _pas(t, 0, T_COMPTE)
        if t < T_FINAL:
            return ZOOM_COMPTE - 0.5 * _pas(t, T_COMPTE, T_FINAL)
        return 1 + (ZOOM_COMPTE - 1.5) * (1 - _ease_out_cubic(_pas(t, T_FINAL, T_FINAL + 0.5)))

    def dibuixa(self, llenç, t):
        z = self._zoom(t)
        W, H = self.foto.size
        w, h = W / z, H / z
        x = min(max(self.centre[0] * W - w / 2, 0), W - w)
        y = min(max(self.centre[1] * H - h / 2, 0), H - h)
        retall = self.foto.resize(self.mida, Image.BICUBIC, box=(x, y, x + w, y + h))
        llenç.paste(retall, (self.x, self.y), self.mascara)


def _enganxa(llenç, capa, y_centre, p, efecte):
    """Enganxa una capa centrada; p (0-1) és com d'avançada està l'entrada."""
    if p <= 0:
        return
    if efecte == "pop" and p < 1:
        e = 0.55 + 0.45 * _ease_out_back(p)
        capa = capa.resize((max(1, int(capa.width * e)), max(1, int(capa.height * e))), Image.BILINEAR)
    elif efecte == "puja":
        y_centre += 60 * (1 - _ease_out_cubic(p))
    mascara = capa.getchannel("A")
    if p < 1:
        alfa = _ease_out_cubic(p)
        mascara = mascara.point(lambda a: int(a * alfa))
    llenç.paste(capa.convert("RGB"), ((AMPLADA - capa.width) // 2, int(y_centre - capa.height / 2)), mascara)


def _escena(foto, nom, bio_ca, bio_en, game_url=None):
    """Prepara totes les capes i torna la funció que dibuixa l'instant t."""
    imatge = _Foto(foto)
    base = estil.fons((AMPLADA, ALCADA))
    estil.centra(base, estil.capa_placa(AMPLADA - 100, 200, "SAPS QUI ÉS?", "WHO IS THIS RIDER?"), Y_TITOL)
    base.alpha_composite(imatge.marc, (imatge.x - VORA, imatge.y - VORA))
    base = base.convert("RGB")

    pista = pista_bio(nom, bio_ca, bio_en)
    capa_pista = _capa_pista(*pista) if pista else None
    capa_nom = _capa_inicials(nom)
    y_nom = Y_PISTES + (capa_pista.height + 50 if capa_pista else 60)
    numeros = [_capa_numero(n) for n in (3, 2, 1)]
    final = [
        (estil.capa_text("COMENTA QUI ÉS!", estil.titol(74), estil.NEGRE), 1275, 0.1, "pop"),
        (estil.capa_text("Comment your answer!", estil.text(60), estil.VERMELL), 1355, 0.25, "puja"),
        (estil.capa_text("Demà, la resposta · Answer tomorrow", estil.text(42, False), estil.NEGRE), 1420, 0.4, "puja"),
    ]
    if game_url:
        url = game_url.replace("https://", "").rstrip("/")
        final.append((estil.capa_pastilla(840, 76, f"JUGA · PLAY   {url}"), 1495, 0.5, "pop"))

    def fotograma(t):
        llenç = base.copy()
        imatge.dibuixa(llenç, t)
        if t < T_FINAL:
            if capa_pista:
                _enganxa(llenç, capa_pista, Y_PISTES + capa_pista.height / 2,
                         _pas(t, T_PISTA_1, T_PISTA_1 + 0.4), "puja")
            inici = T_PISTA_2 if capa_pista else T_PISTA_1
            _enganxa(llenç, capa_nom, y_nom, _pas(t, inici, inici + 0.4), "puja")
            if t >= T_COMPTE:
                n = min(int(t - T_COMPTE), 2)
                _enganxa(llenç, numeros[n], Y_FOTO, _pas(t, T_COMPTE + n, T_COMPTE + n + 0.25), "pop")
        else:
            for capa, y, retard, efecte in final:
                _enganxa(llenç, capa, y, _pas(t, T_FINAL + retard, T_FINAL + retard + 0.35), efecte)
        return llenç

    return fotograma


# -----------------------
# So
# -----------------------
def _escriu_so(cami):
    """Tocs a cada pista i tons de semàfor de sortida al compte enrere (so propi, sense drets)."""
    hz = 44100
    so = np.zeros(int(DURADA * hz))

    def to(t0, freq, durada, volum):
        t = np.arange(int(durada * hz)) / hz
        envolupant = np.minimum(t / 0.005, 1) * np.minimum((durada - t) / (durada * 0.6), 1)
        ona = np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(4 * np.pi * freq * t)
        i = int(t0 * hz)
        so[i:i + len(t)] += volum * envolupant * ona

    for t0 in (T_PISTA_1, T_PISTA_2):
        to(t0, 330, 0.12, 0.25)
    for n in range(3):
        to(T_COMPTE + n, 440, 0.3, 0.4)
    to(T_FINAL, 880, 0.8, 0.4)
    with wave.open(str(cami), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(hz)
        w.writeframes((np.clip(so, -1, 1) * 32767).astype("<i2").tobytes())


def generar_reel(foto, pilot, bio, cami_mp4, game_url=None):
    """pilot: fila de pilots.csv. bio: fila de bios.csv, o None si no en té."""
    bio_ca, bio_en = (str(bio["bio_ca"]), str(bio["bio_en"])) if bio is not None else ("", "")
    cami_so = cami_mp4.with_suffix(".wav")
    try:
        _escriu_so(cami_so)
        fotograma = _escena(foto, pilot["name"], bio_ca, bio_en, game_url)
        codifica_mp4((fotograma(i / FPS) for i in range(int(DURADA * FPS))), cami_mp4, FPS, cami_so)
    finally:
        cami_so.unlink(missing_ok=True)


# -----------------------
# Text
# -----------------------
def text_reel(dia, nom_ahir=None, game_url=None):
    joc = f"🎮 Juga / Play: {game_url}\n\n" if game_url else ""
    ahir = f"✅ Ahir era / Yesterday: {nom_ahir}\n\n" if nom_ahir else ""
    data = dia.strftime("%d/%m/%Y")
    return (
        f"🏍️ Saps quin pilot és? Can you name this rider? ({data})\n\n"
        "👇 Escriu la teva resposta als comentaris i envia-ho a aquell amic que ho sap tot de MotoGP.\n"
        "👇 Drop your answer below and send it to the friend who knows everything about MotoGP.\n"
        "👇 Deja tu respuesta y envíaselo a ese amigo que lo sabe todo de MotoGP.\n\n"
        "⏳ La resposta, demà. Answer tomorrow. La respuesta, mañana.\n\n"
        f"{ahir}{joc}"
        "#MotoGP #WorldSBK #motos #motorcycleracing #PilotDelDia"
    )
