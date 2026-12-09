"""Bot d'Instagram: publica la foto del pilot del dia com a post i com a story.

Fa servir l'API oficial d'Instagram (mai usuari i contrasenya).

Ordres:
  python post_instagram.py preparar  --sortida out/
      Genera out/post-AAAA-MM-DD.jpg (4:5), la story animada out/story-AAAA-MM-DD.mp4,
      una story fixa de reserva out/story-AAAA-MM-DD.jpg (9:16) i out/dia.json.
  python post_instagram.py publicar  --url-base https://.../ --dir out/
      Publica el post i la story a partir de les imatges ja penjades a url-base.
  python post_instagram.py renovar-token --sortida fitxer
      Renova el token de llarga durada (60 dies) i el desa al fitxer.

Variables d'entorn:
  IG_ACCESS_TOKEN  (obligatori) token d'accés.
                   Si comença per "IG" és de l'API amb inici de sessió d'Instagram
                   (graph.instagram.com). Si no, de l'API amb inici de sessió de
                   Facebook (graph.facebook.com) i cal IG_BUSINESS_ID.
  IG_BUSINESS_ID   (opcional amb tokens "IG") id del compte d'Instagram.
  GAME_URL         (opcional) enllaç al joc, per al text i la story.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import pandas as pd
import requests
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

from pilot_del_dia import dia_del_joc, obtenir_pilot_del_dia
from story_animada import generar_story_imatge, generar_story_video

BASE_DIR = Path(__file__).parent
API_VERSION = "v25.0"

POST_MIDA = (1080, 1350)   # 4:5, el format vertical més gran que admet el feed
STORY_MIDA = (1080, 1920)  # 9:16

VERMELL = (225, 30, 40)
BLANC = (255, 255, 255)


# -----------------------
# Imatges
# -----------------------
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


def _text_centrat(draw, y, text, font, fill=BLANC, amplada=1080):
    caixa = draw.textbbox((0, 0), text, font=font)
    x = (amplada - (caixa[2] - caixa[0])) // 2
    draw.text((x, y), text, font=font, fill=fill)
    return y + (caixa[3] - caixa[1])


def _carregar_foto(cami):
    # Algunes fotos són WEBP, PNG o AVIF amb extensió .jpg: les normalitzem a RGB.
    foto = Image.open(cami)
    foto = ImageOps.exif_transpose(foto)
    if foto.mode in ("RGBA", "LA", "P"):
        foto = foto.convert("RGBA")
        fons = Image.new("RGB", foto.size, (0, 0, 0))
        fons.paste(foto, mask=foto.split()[-1])
        foto = fons
    return foto.convert("RGB")


def _llenç(foto, mida, zona_foto):
    """Fons amb la mateixa foto ampliada i difuminada, i la foto sencera al damunt."""
    fons = ImageOps.fit(foto, mida, Image.LANCZOS)
    fons = fons.filter(ImageFilter.GaussianBlur(40))
    fons = ImageEnhance.Brightness(fons).enhance(0.45)

    x0, y0, x1, y1 = zona_foto
    capa = ImageOps.contain(foto, (x1 - x0, y1 - y0), Image.LANCZOS)
    px = x0 + ((x1 - x0) - capa.width) // 2
    py = y0 + ((y1 - y0) - capa.height) // 2
    fons.paste(capa, (px, py))
    return fons


def generar_post(foto, dia):
    w, h = POST_MIDA
    img = _llenç(foto, POST_MIDA, (40, 210, w - 40, h - 150))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, w, 170), fill=VERMELL)
    y = _text_centrat(d, 30, "PILOT DEL DIA", _font(78))
    _text_centrat(d, y + 22, "RIDER OF THE DAY  ·  PILOTO DEL DÍA", _font(32, False))
    _text_centrat(d, h - 110, "Saps qui és?  Who is it?  ¿Quién es?", _font(40))
    _text_centrat(d, h - 55, dia.strftime("%d/%m/%Y"), _font(28, False))
    return img


def text_post(game_url=None):
    joc = f"\n🎮 Play / Juga / Juega: {game_url}\n" if game_url else "\n🎮 Link in bio!\n"
    return (
        "🏍️ RIDER OF THE DAY\n\n"
        "Do you know which rider it is?\n"
        "👇 Comment below!\n\n"
        "--------------------------\n"
        "🏍️ PILOT DEL DIA\n\n"
        "Saps quin pilot és?\n"
        "👇 Respon als comentaris!\n\n"
        "--------------------------\n"
        "🏍️ PILOTO DEL DÍA\n\n"
        "¿Sabes qué piloto es?\n"
        "👇 ¡Déjalo en comentarios!\n"
        f"{joc}\n"
        "#MotoGP #SBK #moto #riders #motorbikes #PilotDelDia"
    )


def preparar(sortida):
    sortida = Path(sortida)
    sortida.mkdir(parents=True, exist_ok=True)
    game_url = os.getenv("GAME_URL") or None

    pilots = pd.read_csv(BASE_DIR / "pilots.csv", sep=";")
    dia = dia_del_joc()
    pilot = obtenir_pilot_del_dia(pilots, dia)
    foto = _carregar_foto(BASE_DIR / "Fotos" / pilot["image"])

    post = f"post-{dia.isoformat()}.jpg"
    story = f"story-{dia.isoformat()}.jpg"
    generar_post(foto, dia).save(sortida / post, "JPEG", quality=92)
    generar_story_imatge(foto, dia, game_url).save(sortida / story, "JPEG", quality=92)

    # Story animada (vídeo). Si no es pot generar, es publicarà la imatge fixa.
    story_video = f"story-{dia.isoformat()}.mp4"
    try:
        generar_story_video(foto, dia, sortida / story_video, game_url)
    except Exception as e:
        print(f"::warning::No s'ha pogut generar la story animada: {e}")
        story_video = None

    info = {
        "dia": dia.isoformat(),
        "pilot_id": int(pilot["id"]),
        "post": post,
        "story": story,
        "story_video": story_video,
        "caption": text_post(game_url),
    }
    (sortida / "dia.json").write_text(json.dumps(info, ensure_ascii=False, indent=2))
    print(f"Dia {info['dia']}: imatges preparades a {sortida}")


# -----------------------
# API d'Instagram
# -----------------------
class ErrorInstagram(Exception):
    pass


class Instagram:
    def __init__(self, token, ig_id=None):
        self.token = token
        if token.startswith("IG"):
            self.host = "https://graph.instagram.com"
            self.ig_id = ig_id or "me"
        else:
            if not ig_id:
                sys.exit("Falta IG_BUSINESS_ID (obligatori amb tokens de Facebook).")
            self.host = "https://graph.facebook.com"
            self.ig_id = ig_id

    def _crida(self, metode, ruta, **params):
        params["access_token"] = self.token
        url = f"{self.host}/{API_VERSION}/{ruta}"
        r = requests.request(metode, url, data=params if metode == "POST" else None,
                             params=params if metode == "GET" else None, timeout=60)
        if not r.ok:
            # No mostrem mai el token: només l'error que retorna l'API.
            print(f"Error {r.status_code} a {ruta}: {r.text}")
            r.raise_for_status()
        return r.json()

    def _espera(self, contenidor):
        for _ in range(36):
            estat = self._crida("GET", contenidor, fields="status_code,status")
            codi = estat.get("status_code")
            if codi == "FINISHED":
                return
            if codi in ("ERROR", "EXPIRED"):
                raise ErrorInstagram(f"Instagram no ha pogut processar el contingut: {estat}")
            time.sleep(10)
        raise ErrorInstagram("Instagram ha trigat massa a processar el contingut.")

    def publica_video_local(self, cami, **params):
        """Penja un vídeo directament (sense URL pública) i el publica."""
        contenidor = self._crida("POST", f"{self.ig_id}/media", upload_type="resumable", **params)["id"]
        dades = Path(cami).read_bytes()
        r = requests.post(
            f"https://rupload.facebook.com/ig-api-upload/{API_VERSION}/{contenidor}",
            headers={"Authorization": f"OAuth {self.token}", "offset": "0",
                     "file_size": str(len(dades))},
            data=dades, timeout=300,
        )
        if not r.ok:
            print(f"Error {r.status_code} penjant el vídeo: {r.text}")
            r.raise_for_status()
        self._espera(contenidor)
        return self._crida("POST", f"{self.ig_id}/media_publish", creation_id=contenidor)["id"]

    def publica(self, **params):
        contenidor = self._crida("POST", f"{self.ig_id}/media", **params)["id"]
        self._espera(contenidor)
        return self._crida("POST", f"{self.ig_id}/media_publish", creation_id=contenidor)["id"]


def publicar(url_base, directori):
    token = os.getenv("IG_ACCESS_TOKEN")
    if not token:
        sys.exit("Falta el secret IG_ACCESS_TOKEN.")
    ig = Instagram(token, os.getenv("IG_BUSINESS_ID") or None)
    info = json.loads((Path(directori) / "dia.json").read_text())
    url_base = url_base.rstrip("/") + "/"

    post_id = ig.publica(image_url=url_base + info["post"], caption=info["caption"])
    print(f"Post publicat: {post_id}")
    if info.get("story_video"):
        try:
            if ig.host == "https://graph.facebook.com":
                story_id = ig.publica_video_local(Path(directori) / info["story_video"],
                                                  media_type="STORIES")
            else:
                story_id = ig.publica(video_url=url_base + info["story_video"], media_type="STORIES")
            print(f"Story animada publicada: {story_id}")
            return
        except (ErrorInstagram, requests.HTTPError) as e:
            print(f"::warning::La story animada ha fallat ({e}). Publico la imatge fixa.")
    story_id = ig.publica(image_url=url_base + info["story"], media_type="STORIES")
    print(f"Story publicada: {story_id}")


def renovar_token(sortida):
    token = os.getenv("IG_ACCESS_TOKEN", "")
    if not token.startswith("IG"):
        print("El token no és de l'API amb inici de sessió d'Instagram: no cal renovar-lo aquí.")
        return
    r = requests.get(
        "https://graph.instagram.com/refresh_access_token",
        params={"grant_type": "ig_refresh_token", "access_token": token},
        timeout=60,
    )
    if not r.ok:
        # Un token de menys de 24 hores encara no es pot renovar: no és greu.
        print(f"::warning::No s'ha pogut renovar el token: {r.text}")
        return
    dades = r.json()
    nou = dades["access_token"]
    print(f"::add-mask::{nou}")
    Path(sortida).write_text(nou)
    dies = int(dades.get("expires_in", 0)) // 86400
    print(f"Token renovat. Caduca d'aquí a {dies} dies.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="ordre", required=True)
    p = sub.add_parser("preparar")
    p.add_argument("--sortida", default="out")
    p = sub.add_parser("publicar")
    p.add_argument("--url-base", required=True)
    p.add_argument("--dir", default="out")
    p = sub.add_parser("renovar-token")
    p.add_argument("--sortida", required=True)
    args = parser.parse_args()

    if args.ordre == "preparar":
        preparar(args.sortida)
    elif args.ordre == "publicar":
        publicar(args.url_base, args.dir)
    else:
        renovar_token(args.sortida)
