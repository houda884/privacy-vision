# Privacy Vision : vidéo-analyse edge respectueuse de la vie privée

Système de vidéo-analyse qui **détecte et suit des personnes, génère des alertes (comptage, intrusion,
maraudage)** et **ne conserve que des données anonymisées** (floutage avant tout stockage ou affichage,
métadonnées sans identité). Il implémente le cahier des charges « Projet 6 » (EF1 à EF9, volets MLOps et DevSecOps).

**Hors périmètre (volontairement)** : reconnaissance faciale, identification de personnes, analyse comportementale
avancée, gestion de milliers de caméras. Les identifiants de piste sont temporaires et ne désignent personne.

```
Caméra RTSP / fichier ─► ingest ─► détection+suivi ─► moteur d'événements ─► alertes MQTT/webhook ─► API ─► Grafana
                                          │                                                        ▲
                                          └─► floutage (SafeFrame) ─► affichage / clips courts ────┘ (clips floutés)
```

## Démarrage rapide (PC, sans matériel edge)

```bash
python -m venv .venv && source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt   # opencv-python (fenêtre) + ultralytics
pip install -e . --no-deps
python scripts/download_models.py                         # détecteur de visages YuNet
pytest -q                                                 # 46 tests

# Vidéo de test : voir docs/DATA.md (vidéo libre de droits ou filmée avec accord). Placez-la ici :
cp ma_video.mp4 samples/demo.mp4
python -m privacyvision run --config configs/cameras.yaml --display
#   q pour quitter ; l'image affichée est TOUJOURS floutée ; les alertes sortent dans data/events.jsonl
```

Sans PyTorch : mettre `detector.backend: hog` dans la config (qualité limitée, pour tester la chaîne).
Flux RTSP : `CAM1_SOURCE='rtsps://user:motdepasse@192.168.1.20/stream' python -m privacyvision run ...`
(identifiants masqués dans les journaux ; reconnexion automatique avec backoff).

## Pile complète (Docker Compose)

```bash
./scripts/init_secrets.sh              # .env aléatoire, comptes+ACL MQTT, certificats TLS (dev)
docker compose up -d --build           # mosquitto, postgres, api, grafana, prometheus
docker compose --profile edge up -d    # + conteneur edge (lit /samples/demo.mp4)
```
- API : http://127.0.0.1:8000/docs (compte `admin`, mot de passe dans `.env` → `PV_ADMIN_PASSWORD`)
- Grafana : http://127.0.0.1:3000 (dashboard « Privacy Vision - Statistiques » préprovisionné)
- Créez ensuite des comptes par rôle via `POST /users` (operator, security, dpo, admin).

## Cartographie du cahier des charges

| Exigence | Où |
|---|---|
| EF1 flux RTSP/fichier + reconnexion | `src/privacyvision/ingest.py` |
| EF2 détection (toutes les N images) | `detect.py` (`YoloPersonTracker`, `SkippingTracker`) |
| EF3 suivi sans identité | ByteTrack (Ultralytics), identifiants temporaires |
| EF4 zones et lignes par caméra | `configs/cameras.yaml`, `config.py` (validation) |
| EF5 entrée/sortie, intrusion, maraudage | `events.py` (testé sur scénarios simulés) |
| EF6 floutage visages/plaques/tête | `blur.py` (`SafeFrame`, fail-closed) |
| EF7 clips d'événements + rétention | `storage.py` (`ClipRecorder`, `purge_expired`) |
| EF8 alertes + statistiques | `alerts.py`, `api/`, Grafana |
| EF9 rôles + journal d'audit | `api/auth.py`, `api/main.py` (`/audit`, double validation) |
| MLOps | `mlops/`, `dvc.yaml`, `params.yaml`, `scripts/pull_model.py` |
| DevSecOps | `.github/workflows/`, `.pre-commit-config.yaml`, `docker/`, `docs/STRIDE.md` |
| Vie privée | `docs/PIA.md`, floutage avant écriture (garanti par typage) |

## Vie privée par conception : comment c'est garanti
1. `Anonymizer` est la **seule** source de `SafeFrame`. Affichage, vidéo de sortie et `ClipRecorder` refusent toute autre image (`TypeError`/`PermissionError`, testé).
2. **Filet de sécurité** : la zone de tête de chaque personne détectée est floutée même si le détecteur de visages échoue.
3. **Fail-closed** : si le floutage plante, l'image entière est pixellisée.
4. Aucune image brute n'est écrite sur disque ; le tampon pré-événement est en mémoire.
5. Événements et API n'acceptent qu'un schéma strict (pas de champ libre) : pas d'identité, pas de biométrie.
6. Rétention automatique (`privacy.retention_days`, 7 à 30 j conseillé). Accès à du non flouté : procédure d'exception à double validation, tracée (`/exceptions`).

## Limites connues (à discuter dans le rapport)
- **Plaques** : aucun poids fourni. Il faut entraîner/ajuster un détecteur sur un petit jeu annoté de plaques marocaines (`privacy.plate_model`). Sans cela, les plaques ne sont pas floutées (avertissement au démarrage).
- **Matériel** : les chiffres de FPS/latence doivent être mesurés sur votre machine (`mlops/evaluate.py`). Les objectifs du cahier (10-15 FPS) sont à valider ; ils ne sont pas garantis ici.
- **Rappel de détection > 90 %** : dépend du jeu de test et des conditions (nuit, pluie) ; à mesurer avec `params.yaml`.
- **Licences** : Ultralytics/YOLO est sous AGPL-3.0 (ou licence commerciale) : à mentionner et respecter. Vérifiez aussi les licences COCO, CrowdHuman, MOT, WIDER FACE.
- Dérive du suivi (changements d'identifiant lors d'occlusions) : possible double comptage ; mesurez l'erreur de comptage.
- Aspects légaux (loi 09-08, CNDP) : `docs/PIA.md` est un modèle de travail, pas un avis juridique.

## Données et entraînement (de COCO au modèle)
```bash
python scripts/prepare_person_dataset.py --images coco/train2017 --ann coco/annotations/instances_train2017.json --out data/person
python mlops/train.py            # ajustement fin personnes (MLflow)
python mlops/train_plates.py     # plaques marocaines (jeu annoté localement dans data/plates)
python mlops/export.py --weights models/person_ft.pt   # ONNX fp32 + INT8
python mlops/evaluate.py --weights models/export/model_int8.onnx --variant int8
python mlops/quality_gate.py --metrics reports/metrics_int8.json
```

## Commandes utiles
`make test` · `make lint` · `make security` · `python mlops/eval_events.py` · `python -m privacyvision purge --config configs/cameras.yaml`
---

## 🎥 Vidéos de démonstration

| # | Fichier | Description |
|---|---|---|
| 1 | `samples/demo.mp4` | Vidéo originale (extrait piétons MOT17, 1920x1080, 8 s) - CC BY-NC-SA 3.0 |
| 2 | `samples/demo_720p.mp4` | Démo pipeline piétons 720p (YOLOv8n + ByteTrack + zones + floutage têtes) |
| 3 | `samples/demo_ma_plates_long.mp4` | Démo floutage plaques marocaines synthétiques (`models/plates.pt`, `plate_conf: 0.15`) |

### Commandes de lancement

Vidéo originale :
    python -m privacyvision run --config configs\cameras.yaml --source samples\demo.mp4 --display

Vidéo démo piétons (mettre plate_model: null dans configs/cameras.yaml) :
    python -m privacyvision run --config configs\cameras.yaml --source samples\demo_720p.mp4 --display

Vidéo plaques marocaines (mettre plate_model: models/plates.pt et plate_conf: 0.15) :
    python -m privacyvision run --config configs\cameras.yaml --source samples\demo_ma_plates_long.mp4 --display

### Clips d'événements floutés

Les clips d'événements sont générés dans :

    data/clips/cam_demo/<AAAAMMJJ>/<heure>_<hash>.mp4

Ouvrir le dernier clip :

    $clip = Get-ChildItem data\clips -Recurse -Filter *.mp4 | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    Start-Process $clip.FullName

Note vie privée : aucune vidéo brute identifiable n'est versionnée.
samples/demo_long.mp4 (~641 Mo) reste hors Git et peut être régénéré avec ffmpeg -stream_loop.
