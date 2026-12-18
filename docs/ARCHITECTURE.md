# Architecture technique

```mermaid
flowchart LR
  CAM[Caméra RTSPS / fichier] --> ING[ingest : reconnexion, dernière image]
  ING --> DET[Détection YOLO INT8 + ByteTrack]
  DET --> EVT[Moteur d'événements : zones, lignes, durée]
  EVT -->|métadonnées sans identité| MQ[(MQTT TLS)]
  ING --> BLR[Anonymizer : visages, plaques, tête]
  DET --> BLR
  BLR -->|SafeFrame| REC[ClipRecorder : clips d'événements]
  BLR -->|SafeFrame| UI[Affichage opérateur]
  REC --> VOL[(Volume clips + rétention)]
  MQ --> API[FastAPI : rôles, audit]
  API --> PG[(PostgreSQL)]
  PG --> GF[Grafana]
  DET -.-> PROM[Prometheus : FPS, température, charge]
  PROM --> GF
```

| Couche (cahier) | Choix réalisé |
|---|---|
| Détection | YOLO nano (Ultralytics) ; ONNX fp32 / INT8 (`mlops/export.py`) ; TensorRT/OpenVINO via `yolo export` |
| Suivi | ByteTrack (sans réidentification biométrique) ; `IoUTracker` de secours |
| Floutage | YuNet (visages), Haar de secours, détecteur de plaques YOLO configurable, flou gaussien/pixellisation |
| Flux | OpenCV/FFmpeg (RTSP sur TCP), lecture « dernière image » |
| Messagerie | MQTT Mosquitto, TLS, comptes séparés edge (écriture) / api (lecture), ACL |
| Service central | FastAPI + SQLAlchemy ; PostgreSQL (SQLite en test) |
| Tableau de bord | Grafana (compte base en lecture seule) |
| Conteneurs | Docker Compose ; images non root, FS en lecture seule, `cap_drop: ALL` |
| Suivi ML | MLflow + DVC |
| Supervision | Prometheus + Grafana ; dérive par test KS (`mlops/monitor_drift.py`) |

## Choix de conception
- **Horodatage vidéo** pour les fichiers (déterministe, rejouable) ; horloge réelle pour le live.
- **Alerte avant floutage** : l'événement est publié dès détection (latence < 2 s visée) ; seule la vidéo attend le floutage.
- **Coordonnées normalisées** : une même configuration de zone suit un changement de résolution.
- **Déploiement canary** : `cameras[].channel` + alias MLflow `canary`/`production` + `scripts/pull_model.py`.
