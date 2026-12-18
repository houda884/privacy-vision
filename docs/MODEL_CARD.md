# Fiche modèle : détecteur de personnes (modèle à compléter après entraînement)

| Champ | Valeur |
|---|---|
| Nom / version | `privacyvision-person` v__ (alias : canary / production) |
| Base | YOLO nano (Ultralytics, licence AGPL-3.0), ajusté sur __ |
| Entrée / sortie | image BGR 640 px → boîtes « person » ; suivi ByteTrack |
| Données d'entraînement | COCO-personnes (__ images), CrowdHuman (__) ; versions DVC : __ |
| Données de test fixe | __ images, conditions : jour / nuit / foule |
| Métriques | mAP50 __, rappel __, précision __, FPS __ (matériel : __), taille __ Mo |
| Variantes | fp32 : __ ; INT8 : __ (perte de mAP : __) |
| Empreinte | sha256 __ (étiquette du registre MLflow) ; signature Cosign __ |
| Usage prévu | comptage, intrusion, maraudage, avec floutage et rétention limitée |
| Usages exclus | identification, reconnaissance faciale, suivi individuel nominatif |
| Limites connues | nuit, pluie, occlusions, personnes petites ou éloignées, biais de population |
| Détecteur de visages | YuNet 2023mar (MIT), sha256 __ (voir `scripts/download_models.py`) |
| Détecteur de plaques | __ (jeu local annoté : __ images) |
| Responsable / date | __ |
