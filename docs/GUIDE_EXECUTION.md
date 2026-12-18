# Guide d'exécution pas à pas (PC)

## 0. Prérequis
Python 3.10 à 3.12, Git, (facultatif) FFmpeg et Docker Desktop. Un GPU n'est pas nécessaire : comptez quelques FPS sur CPU avec YOLO nano.

## 1. Installer
```bash
cd privacy-vision
python -m venv .venv
source .venv/bin/activate            # Windows : .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
pip install -e . --no-deps
python scripts/download_models.py    # détecteur de visages YuNet
pytest -q                            # attendu : 46 passed
```

## 2. Obtenir une vidéo de test (voir les sources vérifiées ci-dessous)
Placez le résultat dans `samples/demo.mp4`.

**Option A : vidéo libre (la plus rapide).** Mixkit (licence Mixkit, téléchargement sans filigrane) :
- https://mixkit.co/free-stock-video/pedestrian/
- https://mixkit.co/free-stock-video/crosswalk/
- https://mixkit.co/free-stock-video/zebra-crossing/

Choisissez une vue **fixe et en hauteur** (passage piéton, carrefour vu d'en haut, place). Évitez les plans qui bougent ou en accéléré :
ils dégradent détection et comptage. Cliquez sur la vidéo puis « Download » (le fichier peut avoir un nom quelconque). Relisez la licence sur le site avant tout usage.

**Option B : MOT17 (recherche, avec vérité terrain).** Site officiel : https://motchallenge.net/ (section MOT17). Licence indiquée par les miroirs : CC BY-NC-SA 3.0 (usage non commercial,
avec conditions éventuelles pour les images de tiers). Les séquences sont des suites d'images : 
```bash
python scripts/frames_to_video.py MOT17/train/MOT17-04-DPM/img1 samples/demo.mp4 --fps 30 --seconds 90
```
(La 04 est une caméra fixe en hauteur ; vérifiez la description de chaque séquence avant de la choisir.)

**Option C : filmer vous-même** (recommandé pour l'évaluation) : plan fixe en hauteur, 1 à 2 minutes, volontaires consentants (3 entrées, 2 sorties, 1 intrusion, 1 personne immobile > 30 s).

**Réduire / convertir** (FFmpeg) : `ffmpeg -i video.mp4 -t 90 -vf scale=1280:-2 -r 15 -an samples/demo.mp4`

## 3. Régler les lignes et zones sur VOTRE scène
```bash
python scripts/preview_config.py --config configs/cameras.yaml --show
```
Ouvrez `data/preview.png`, puis modifiez dans `configs/cameras.yaml` les coordonnées (0 à 1) de la ligne `entree` et des zones. Répétez jusqu'à ce que les tracés soient bien placés.
Rappel : une ligne dessinée de gauche à droite compte « in » les passages du haut vers le bas (`invert: true` pour inverser).

## 4. Lancer l'analyse
```bash
python -m privacyvision run --config configs/cameras.yaml --display --output data/sortie_floutee.mp4
```
- `q` quitte. L'image affichée est **toujours floutée** (têtes, visages).
- Alertes : `data/events.jsonl`. Clips d'événements floutés : `data/clips/cam1/AAAAMMJJ/`. Statistiques de dérive : `data/stats_cam1.csv`.
- Premier lancement : Ultralytics télécharge `yolov8n.pt` (connexion Internet requise).
- Sans PyTorch ou pour tester la chaîne : mettez `detector.backend: hog` dans la config.
- Trop lent ? `detect_every_n: 2` ou `3` dans la config de la caméra, ou `imgsz: 480`.

## 5. Vérifier que ça marche (liste de contrôle)
- [ ] La fenêtre montre des visages/têtes floutés, jamais nets.
- [ ] Un passage de la ligne produit `line_in` / `line_out` dans `data/events.jsonl`.
- [ ] Entrer dans la zone interdite produit `intrusion` ; rester > `max_dwell_s` dans `hall` produit `loitering`.
- [ ] Un fichier `.mp4` + `.json` apparaît dans `data/clips/` ; ouvrez-le : tout est flouté.
- [ ] `python -m privacyvision purge --config configs/cameras.yaml` supprime les clips plus vieux que `retention_days`.

## 6. Mesurer (pour le rapport)
```bash
python mlops/eval_events.py                       # événements simulés
python scripts/prepare_person_dataset.py ...      # voir README (COCO)
python mlops/train.py && python mlops/export.py --weights models/person_ft.pt
python mlops/evaluate.py --weights models/export/model_int8.onnx --variant int8
python mlops/eval_blur.py --images ... --labels ...   # rappel de floutage (WIDER FACE)
python mlops/quality_gate.py --metrics reports/metrics_int8.json
```
Interface MLflow : `mlflow ui` puis http://127.0.0.1:5000. Comptage réel : comparez le total de `line_in`/`line_out` avec votre comptage manuel de la vidéo.

## 7. Pile complète (facultatif, Docker)
```bash
./scripts/init_secrets.sh          # Git Bash ou WSL sous Windows
docker compose up -d --build
docker compose --profile edge up -d
```
API : http://127.0.0.1:8000/docs · Grafana : http://127.0.0.1:3000 · mots de passe dans `.env`.

## 8. Problèmes fréquents
| Symptôme | Cause / solution |
|---|---|
| `ModuleNotFoundError: privacyvision` | `pip install -e . --no-deps` (ou `export PYTHONPATH=src`) |
| Pas de fenêtre / erreur `imshow` | `opencv-python-headless` installé : `pip uninstall opencv-python-headless` puis `pip install opencv-python` |
| « modèle YuNet absent » | `python scripts/download_models.py` |
| Aucun événement | Vérifiez zones/ligne avec `preview_config.py` ; baissez `detector.conf` à 0.25 ; vérifiez que la vidéo contient des personnes entières |
| Trop de faux comptages | Augmentez `conf`, vérifiez la position de la ligne (loin des bords, perpendiculaire aux trajectoires) |
| Très lent | `detect_every_n`, `imgsz` plus petit, vidéo en 720p, export ONNX |
