"""Lògica compartida per saber quin és el pilot del dia.

La fan servir tant el joc (joc_motos.py) com el bot d'Instagram
(post_instagram.py), així tots dos mostren sempre el mateix pilot.
"""
import hashlib
import random
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

ZONA = ZoneInfo("Europe/Madrid")
HORA_CANVI = 8  # el pilot del dia canvia a les 08:00 hora de Madrid
DATA_INICI = datetime(2025, 12, 24).date()


def dia_del_joc(ara=None):
    ara = ara or datetime.now(ZONA)
    if ara.hour < HORA_CANVI:
        ara -= timedelta(days=1)
    return ara.date()


def obtenir_pilot_del_dia(pilots, avui=None):
    avui = avui or dia_del_joc()
    n = len(pilots)

    dies_passats = (avui - DATA_INICI).days
    cicle = dies_passats // n
    posicio = dies_passats % n

    seed = int(hashlib.sha256(f"pilot-{cicle}".encode()).hexdigest(), 16)
    rng = random.Random(seed)

    ids = pilots["id"].tolist()
    rng.shuffle(ids)
    id_pilot = ids[posicio]

    return pilots[pilots["id"] == id_pilot].iloc[0]
