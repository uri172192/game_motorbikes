# Publicació automàtica a Instagram

Cada dia a les 08:30 (09:30 a l'estiu) el workflow **Instagram Post Bot**:

1. Calcula el pilot del dia amb la mateixa lògica que el joc (`pilot_del_dia.py`).
2. Genera el Reel (vídeo 9:16 de 10 segons, `reel_instagram.py`): la foto comença molt ampliada i es va obrint mentre surten les pistes (una frase de `bios.csv` sense el nom del pilot, i les inicials) i un compte enrere. No diu el nom: la resposta surt l'endemà, al text del Reel següent.
3. Genera la story animada (vídeo 9:16 de 9 segons, en català i anglès, on els elements apareixen un darrere l'altre), amb l'estil "dorsal" groc i negre (fonts Bungee i Rajdhani, a `fonts/`). Si el vídeo falla, publica la story com a imatge fixa.
4. Les penja a la branca `instagram-media` perquè tinguin una URL pública.
5. Publica el Reel, també al feed. Si Instagram el rebutja tots tres cops, publica en el seu lloc la foto (imatge 4:5, 1080×1350) amb el mateix text. Abans de publicar mira si el d'avui ja és al compte, per no repetir-lo.
6. Publica la story. Es marca a part del Reel: si només falla un dels dos, l'execució següent torna a provar aquest i prou.
7. Renova el token d'accés perquè no caduqui.

Alguns dies Instagram rebutja la pujada d'un vídeo sense motiu aparent. El bot ho prova fins a tres vegades, tant amb la story com amb el Reel.

Només fa servir l'API oficial d'Instagram. No cal (ni s'ha de) guardar l'usuari i la contrasenya enlloc.

## Configuració (un sol cop)

### 1. Compte professional

A l'app d'Instagram, amb el compte de motos: **Configuració → Tipus de compte i eines → Canvia a compte professional** (Creador o Empresa). Ha de ser un compte **públic**. Amb aquest mètode no cal cap pàgina de Facebook.

### 2. App de Meta

1. Entra a <https://developers.facebook.com/apps> amb el teu Facebook i fes **Crear app**.
2. Tipus de cas d'ús: **Altres** → tipus d'app: **Empresa (Business)** → posa-li un nom (p. ex. `MotoGuess bot`).
3. Al tauler de l'app, busca el producte **Instagram** i fes **Configurar**. S'afegeix "Configuració de l'API amb inici de sessió d'Instagram".
4. A l'apartat **Generar tokens d'accés**, fes **Afegir compte** i inicia sessió amb el compte de motos. Accepta els permisos (com a mínim `instagram_business_basic` i `instagram_business_content_publish`).
   - Si Instagram et diu que el compte ha d'acceptar una invitació: a l'app d'Instagram, **Configuració → Apps i llocs web → Invitacions de provador** i accepta-la.
5. Al costat del compte, fes **Generar token** i copia'l. És un token de llarga durada (60 dies) i comença per `IG`.

L'app pot quedar en mode desenvolupament: per publicar al teu propi compte no cal la revisió de Meta.

### 3. Secrets del repositori

A GitHub: **Settings → Secrets and variables → Actions → New repository secret**.

| Secret | Valor |
|---|---|
| `IG_ACCESS_TOKEN` | El token del pas anterior. |
| `GH_PAT_SECRETS` | (Recomanat) Un token de GitHub perquè el bot pugui desar el token d'Instagram renovat. Mira el pas 4. |

`IG_BUSINESS_ID` no cal amb aquest mètode. Només és necessari si fas servir un token de Facebook (`EAA...`) en lloc d'un d'Instagram.

L'enllaç del joc (https://motoguess.streamlit.app) surt al text del Reel, al vídeo i a la story. Per canviar-lo, crea la variable `GAME_URL` a la pestanya **Variables**.

**No enganxis mai el token en un xat, un issue ni un fitxer del repo.**

### 4. Renovació automàtica del token

El token d'Instagram caduca als 60 dies si no es renova. El workflow el renova cada dia, però per desar el nou valor necessita permís per escriure secrets:

1. <https://github.com/settings/personal-access-tokens/new> (fine-grained token).
2. Repository access: **Only select repositories → game_motorbikes**.
3. Permissions → Repository permissions → **Secrets: Read and write**.
4. Caducitat: la més llarga que vulguis (fins a 1 any).
5. Desa'l com a secret `GH_PAT_SECRETS`.

Sense aquest secret tot funciona igual, però cada 60 dies hauràs de generar un token nou (pas 2.5) i substituir `IG_ACCESS_TOKEN`.

### 5. Activar el workflow

El workflow estava desactivat. A **Actions → Instagram Post Bot → Enable workflow**. Per provar-lo sense esperar a l'endemà: **Run workflow**. Si avui ja s'ha publicat, no torna a publicar, tret que marquis *Publica encara que avui ja s'hagi publicat*.

### 6. Cron extern perquè s'executi cada dia (recomanat)

GitHub llança les execucions programades amb hores de retard o se les salta (el 12/12 no en va llançar cap fins a les 00:17 de l'endemà). Per assegurar la publicació cada matí, un servei extern gratuït llança el workflow per l'API. Les execucions programades de GitHub es queden com a reserva: si el dia ja està publicat, no tornen a publicar.

**Token per llançar el workflow**

1. <https://github.com/settings/personal-access-tokens/new> (fine-grained token).
2. Repository access: **Only select repositories → game_motorbikes**.
3. Permissions → Repository permissions → **Actions: Read and write**.
4. Caducitat: la més llarga que vulguis (fins a 1 any). Apunta't quan caduca.

**Feina a cron-job.org**

1. Crea un compte a <https://cron-job.org> i fes **Create cronjob**.
2. URL: `https://api.github.com/repos/uri172192/game_motorbikes/actions/workflows/instagram_post.yml/dispatches`
3. Execution schedule: **Every day at 08:05**, amb la zona horària **Europe/Madrid** (al teu perfil o a la mateixa feina).
4. Pestanya **Advanced**:
   - Request method: **POST**
   - Headers:
     - `Authorization: Bearer <el token>`
     - `Accept: application/vnd.github+json`
     - `X-GitHub-Api-Version: 2022-11-28`
   - Request body: `{"ref":"main"}`
5. Desa i prem **Test run**: ha de tornar **204**. Un 401 vol dir token incorrecte; un 403 o 404, que al token li falta el permís *Actions*.

Si vols una segona oportunitat per si GitHub falla, crea una altra feina igual a les 09:05: si el dia ja està publicat, acaba en pocs segons sense publicar res.

## Provar les imatges en local

```bash
pip install -r requirements.txt
python post_instagram.py preparar --sortida out
```

Les imatges i els vídeos queden a `out/`.
