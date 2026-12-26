# Fiche modèle – Privacy Vision

## Détecteur de personnes
- Modèle : YOLOv8n (pré-entraîné COCO, classe person)
- Formats : yolov8n.pt / ONNX FP32 / ONNX INT8

### Métriques mesurées (i5-8350U, imgsz=416, data/calib)
| Variante | Taille | Précision | Rappel | FPS (local) |
|---|---:|---:|---:|---:|
| PyTorch .pt | 6,25 Mo | réf | réf | 17,07 |
| ONNX FP32 (conf 0.25) | 12,26 Mo | 61,6 % | **93 %** | 4,97 |
| ONNX FP32 (conf 0.05) | 12,26 Mo | 29,4 % | 100 % | 1,54 |
| ONNX INT8 (calib 16 img) | **3,37 Mo** | 0 % | 0 % | **7,79** |

- **Rappel 93 %** à conf 0.25 → dépasse l'objectif > 90 %
- **INT8** : calibration insuffisante (16 images) → rappel 0 %. Nécessite calibration ≥ 500 images ou QAT.
- **Floutage** : 57/57 personnes floutées, `blur_failures: 0`, couverture 100 %.

## Détecteur de plaques marocaines
- Modèle : models/plates.pt (YOLOv8n fine-tuné)
- Données : data/plates (60/15) + data/plates_video (80/20), synthétiques
- Seuils : plate_conf 0.15 (vidéo synth.) / 0.35 (nuit piétons)
- Limites : jeu annoté réel marocain requis en production
