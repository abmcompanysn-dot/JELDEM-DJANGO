# JELdem — magasin sans caisse

JELdem est une adaptation du projet étudiant *Justwalkout-Cashierless-checkout-system*
pour un vrai magasin : entrée/sortie par reconnaissance faciale, panier tenu côté
serveur, et détection automatique des produits pris en rayon par une caméra
(remplace le scan de code-barres manuel de l'original).

Deux caméras MAHU Vision (protocole propriétaire PPPP, pas RTSP) sont pontées en
MJPEG par [cam-reverse](https://github.com/DavidVentura/cam-reverse) (dépôt
`MAHU-VISION`, doit tourner sur la même machine/réseau que les caméras) :

- **cam1** — entrée/sortie, utilisée par la reconnaissance faciale
- **cam2** — rayon produits, utilisée par le service de détection

## Architecture

```
Caméras PPPP ──(UDP 32108)──> cam-reverse ──MJPEG (:5000)──┬──> Face_Recog (cam1)
                                                              └──> cv_service (cam2)
                                                                        │
                                                                        ▼
                                                              POST /api/cart/add/
                                                                        │
                                                                        ▼
                                                              JELdem (Django) ──> DB
```

### `Face_Recog` — entrée/sortie

- `camera_stream.py` : construit les URLs `http://<CAM_BRIDGE_HOST>/camera/<devId>`
  vers cam-reverse (au lieu de `cv2.VideoCapture(0)` sur webcam locale, comme dans
  le projet d'origine) et fournit des wrappers `safe_imshow`/`safe_waitkey`/
  `safe_destroy_windows` qui avalent les erreurs `cv2.error` quand il n'y a pas
  d'affichage (conteneur Docker headless).
- `enterFace.py` / `exitFace.py` / `detection.py` : capture depuis cam1, détection
  de visage (Haar cascade OpenCV) puis reconnaissance (LBPH via `face_recognition`
  + `dlib-bin`, wheel précompilée pour éviter de compiler dlib).
- À la connexion réussie, `store.views.checkIn` ouvre une `Visit`.

### `store` — panier et Visit

Dans le projet d'origine, "qui est dans le magasin" et son panier vivaient dans la
session du navigateur (`request.session['cart']`) — inutilisable par un service
tournant en arrière-plan (le détecteur CV n'est pas un navigateur). `store/models.py`
introduit donc `Visit` comme source de vérité côté serveur :

- `Visit.start(customer_id)` — ouverte au check-in
- `Visit.get_active_visit()` — la visite en cours (une seule à la fois)
- `visit.add_product(product_id)` — incrémente le panier (JSON) sur la Visit
- `visit.close()` — fermée au check-out, calcule la facture

`store/views.py` expose `POST /api/cart/add/` (`{"product_id": ...}`), le point
d'entrée utilisé par `cv_service` pour ajouter un produit détecté sans scan manuel.
Le scan de QR code (`QRcode.py`, sur cam2) reste disponible en repli manuel.

### `cv_service` — détection produit (pipeline à 3 étages)

Processus Python autonome, **venv séparé** (pas de dépendance à Django/dlib),
qui tourne en continu et regarde le flux de cam2 :

1. **Détection de main** — MediaPipe `HandLandmarker` (Tasks API — l'ancienne API
   `mediapipe.solutions.hands` n'existe plus depuis mediapipe 1.0.0) repère les
   mains dans chaque frame.
2. **Suivi de position** — une zone rayon fixe (ROI) est définie une fois via
   `select_roi.py` (clic-glisser, sauvé dans `roi.json`) ; on teste si un
   point de la main tombe dans cette zone.
3. **Événement d'interaction** — quand une main *entre puis ressort* de la ROI
   (main qui prend/repose un produit), la zone est découpée et classifiée par un
   modèle YOLOv8-classification (`cv_service/models/product_classifier.pt`).
   Si la confiance dépasse `CONFIDENCE_THRESHOLD` (0.6), le produit est envoyé
   à `/api/cart/add/`. Un cooldown de 3s évite les doublons.

Si `product_classifier.pt` est absent, le service tourne quand même (mode
"hand-tracking seul" : les prises sont loguées mais rien n'est ajouté au panier).

### Entraîner le classifieur produit

Deux chemins, au choix :

- **`tools/capture_product_photos.py`** — se connecte à cam2, prend ~40 photos
  par produit dans `dataset/raw/<product_id>/` (faire tourner l'objet devant la
  caméra). Un dossier par produit = classification, pas besoin d'annoter des
  bounding boxes.
- **`notebooks/train_product_classifier.ipynb`** — entraînement sur Google Colab
  (GPU gratuit), fine-tune `yolov8n-cls.pt` sur `dataset/raw/`, télécharge
  `best.pt` à déposer dans `cv_service/models/product_classifier.pt`.
- **`tools/train_classifier.py`** — même entraînement mais **entièrement
  automatique, en local sur CPU** (pas de Colab, pas d'étape manuelle) :
  split train/val, entraîne, écrit directement le `.pt` au bon endroit.

## Faire tourner en local

```sh
python -m venv venv
venv\Scripts\pip install -r requirements.txt
venv\Scripts\python manage.py migrate
venv\Scripts\python manage.py runserver
```

SQLite par défaut (`db.sqlite3`), aucune config nécessaire. cam-reverse doit
tourner à côté (`localhost:5000` par défaut, voir dépôt `MAHU-VISION`).

Pour lancer aussi la détection produit :
```sh
cd cv_service
python -m venv venv
venv\Scripts\pip install -r requirements.txt
venv\Scripts\python main.py
```

## Déploiement Docker

`docker-compose.yml` définit trois services : `jeldem-web` (Django+gunicorn),
`jeldem-cv-service`, `postgres`. `cam-reverse` **n'est volontairement pas
conteneurisé** — il a besoin de diffuser en broadcast UDP brut pour découvrir les
caméras, ce qui ne passe pas proprement dans Docker Desktop sur Windows ; il
continue de tourner nativement sur l'hôte qui a accès au réseau des caméras.

Variables d'environnement (fichier `.env` à côté de `docker-compose.yml`) :

| Variable | Rôle | Défaut |
|---|---|---|
| `SECRET_KEY` | clé Django — **obligatoire en prod**, pas de valeur par défaut en conteneur | — |
| `DEBUG` | `true`/`false` | `false` en conteneur |
| `ALLOWED_HOSTS` | domaines autorisés, séparés par des virgules | `*` |
| `DB_PASSWORD` | mot de passe Postgres | `jeldem` |
| `CAM_BRIDGE_HOST` | où joindre cam-reverse (`host:port`) | `host.docker.internal:5000` |

```sh
docker compose up --build -d
```

`CAM_BRIDGE_HOST` doit pointer vers une machine qui a réellement accès au réseau
des caméras — si le déploiement est sur un serveur distant, cam-reverse (sur le
PC local) doit être joignable depuis ce serveur (VPN type Tailscale, ou tunnel),
sinon `Face_Recog` et `cv_service` ne pourront pas lire les flux caméra.

## État actuel / limites connues

- `cv_service/roi.json` contient une valeur de départ approximative — à ajuster
  avec `select_roi.py` une fois les vraies étagères en place.
- `cv_service/models/product_classifier.pt` n'existe que si un entraînement a
  été fait sur de vrais produits (`capture_product_photos.py` puis
  `train_classifier.py` ou le notebook Colab).
- Les deux caméras MAHU Vision peuvent décrocher du réseau WiFi de façon
  intermittente (matériel/routeur, pas un bug logiciel) — cam-reverse retente la
  connexion automatiquement en continu (voir README du dépôt `MAHU-VISION`).
