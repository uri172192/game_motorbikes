"""Bot d'Instagram: publica la foto del pilot del dia com a post i com a story.

Fa servir l'API oficial d'Instagram (mai usuari i contrasenya).

Ordres:
  python post_instagram.py preparar  --sortida out/
      Genera out/post-AAAA-MM-DD.jpg (4:5), la story animada out/story-AAAA-MM-DD.mp4,
      una story fixa de reserva out/story-AAAA-MM-DD.jpg (9:16), el Reel
      out/reel-AAAA-MM-DD.mp4 i out/dia.json.
  python post_instagram.py publicar  --url-base https://.../ --dir out/
      Publica el post i la story a partir de les imatges ja penjades a url-base.
  python post_instagram.py publicar-reel --url-base https://.../ --dir out/
      Publica el Reel, si avui encara no hi és. Amb --forcar no ho comprova.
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
from datetime import timedelta
from pathlib import Path

import pandas as pd
import requests
from PIL import Image, ImageOps

import estil

from pilot_del_dia import dia_del_joc, obtenir_pilot_del_dia
from reel_instagram import PORTADA_MS, generar_reel, text_reel
from story_animada import generar_story_imatge, generar_story_video

BASE_DIR = Path(__file__).parent
API_VERSION = "v25.0"

POST_MIDA = (1080, 1350)   # 4:5, el format vertical més gran que admet el feed
STORY_MIDA = (1080, 1920)  # 9:16



# -----------------------
# Imatges
# -----------------------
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


def generar_post(foto, dia):
    """Post 4:5 amb l'estil dorsal (fons groc, caixes negres)."""
    w, h = POST_MIDA
    img = estil.fons(POST_MIDA)
    img.alpha_composite(estil.capa_placa(w - 80, 190, "PILOT DEL DIA", "RIDER OF THE DAY"), (40, 40))
    estil.centra(img, estil.capa_foto(foto, w - 100, 690), 270 + 690 / 2)
    estil.centra(img, estil.capa_text("SAPS QUI ÉS?", estil.titol(88), estil.NEGRE), 1060)
    estil.centra(img, estil.capa_text("WHO IS IT?", estil.text(68), estil.VERMELL), 1150)
    estil.centra(img, estil.capa_text(dia.strftime("%d/%m/%Y"), estil.text(38), estil.NEGRE), 1275)
    return img.convert("RGB")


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

    # Reel. Si no es pot generar, el post i la story es publiquen igualment.
    reel = f"reel-{dia.isoformat()}.mp4"
    try:
        bios = pd.read_csv(BASE_DIR / "bios.csv", sep=";")
        bio = bios[bios["id"] == pilot["id"]]
        generar_reel(foto, pilot, bio.iloc[0] if len(bio) else None, sortida / reel, game_url)
    except Exception as e:
        print(f"::warning::No s'ha pogut generar el Reel: {e}")
        reel = None
    ahir = obtenir_pilot_del_dia(pilots, dia - timedelta(days=1))

    info = {
        "dia": dia.isoformat(),
        "pilot_id": int(pilot["id"]),
        "post": post,
        "story": story,
        "story_video": story_video,
        "caption": text_post(game_url),
        "reel": reel,
        "reel_caption": text_reel(dia, ahir["name"], game_url),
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

    def _puja_video(self, cami, **params):
        """Penja un vídeo directament (sense URL pública) i torna el contenidor."""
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
        return contenidor

    def publica_video(self, cami, url, intents=3, **params):
        """Publica un vídeo i ho torna a provar si Instagram en rebutja la pujada.

        La pujada directa falla alguns dies amb un "ProcessingFailedError" que no
        depèn del vídeo. Cada intent fa servir un contenidor nou i l'últim passa la
        URL pública en lloc de pujar el fitxer. Un error al pas final de publicar
        no es reintenta, perquè el vídeo podria haver sortit igualment.
        """
        for intent in range(1, intents + 1):
            try:
                if self.host == "https://graph.facebook.com" and intent < intents:
                    contenidor = self._puja_video(cami, **params)
                else:
                    contenidor = self._crida("POST", f"{self.ig_id}/media", video_url=url, **params)["id"]
                self._espera(contenidor)
                break
            except (ErrorInstagram, requests.RequestException) as e:
                if intent == intents:
                    raise
                print(f"Intent {intent} de {intents} fallit ({type(e).__name__}). Ho torno a provar.")
                time.sleep(20 * intent)
        return self._crida("POST", f"{self.ig_id}/media_publish", creation_id=contenidor)["id"]

    def reel_ja_publicat(self, text):
        """Diu si entre les últimes publicacions ja hi ha un Reel amb aquest text."""
        dades = self._crida("GET", f"{self.ig_id}/media", fields="caption,media_product_type", limit=15)
        return any(m.get("media_product_type") == "REELS" and (m.get("caption") or "").strip() == text.strip()
                   for m in dades.get("data", []))

    def publica(self, **params):
        contenidor = self._crida("POST", f"{self.ig_id}/media", **params)["id"]
        self._espera(contenidor)
        return self._crida("POST", f"{self.ig_id}/media_publish", creation_id=contenidor)["id"]


def _connecta():
    token = os.getenv("IG_ACCESS_TOKEN")
    if not token:
        sys.exit("Falta el secret IG_ACCESS_TOKEN.")
    return Instagram(token, os.getenv("IG_BUSINESS_ID") or None)


def publicar_reel(url_base, directori, forcar=False):
    ig = _connecta()
    info = json.loads((Path(directori) / "dia.json").read_text())
    if not info.get("reel"):
        sys.exit("Avui no s'ha pogut generar el Reel.")
    if not forcar and ig.reel_ja_publicat(info["reel_caption"]):
        print("El Reel d'avui ja és a Instagram. No el torno a publicar.")
        return
    reel_id = ig.publica_video(
        Path(directori) / info["reel"], url_base.rstrip("/") + "/" + info["reel"],
        media_type="REELS", caption=info["reel_caption"], share_to_feed="true", thumb_offset=PORTADA_MS,
    )
    print(f"Reel publicat: {reel_id}")


def publicar(url_base, directori):
    ig = _connecta()
    info = json.loads((Path(directori) / "dia.json").read_text())
    url_base = url_base.rstrip("/") + "/"

    post_id = ig.publica(image_url=url_base + info["post"], caption=info["caption"])
    print(f"Post publicat: {post_id}")
    if info.get("story_video"):
        try:
            story_id = ig.publica_video(Path(directori) / info["story_video"],
                                        url_base + info["story_video"], media_type="STORIES")
            print(f"Story animada publicada: {story_id}")
            return
        except (ErrorInstagram, requests.RequestException) as e:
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
    p = sub.add_parser("publicar-reel")
    p.add_argument("--url-base", required=True)
    p.add_argument("--dir", default="out")
    p.add_argument("--forcar", action="store_true")
    p = sub.add_parser("renovar-token")
    p.add_argument("--sortida", required=True)
    args = parser.parse_args()

    if args.ordre == "preparar":
        preparar(args.sortida)
    elif args.ordre == "publicar":
        publicar(args.url_base, args.dir)
    elif args.ordre == "publicar-reel":
        publicar_reel(args.url_base, args.dir, args.forcar)
    else:
        renovar_token(args.sortida)
