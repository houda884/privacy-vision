# Présentation de 10 minutes (10 diapositives, ~1 min chacune)

1. **Problème** : compter et protéger sans stocker de visages (risques vie privée et conformité).
2. **Principe** : vidéo-analyse en périphérie, données anonymisées, périmètre exclu (pas de reconnaissance faciale).
3. **Architecture** : schéma de flux, ce qui reste sur l'edge et ce qui part (métadonnées seulement).
4. **Détection et suivi** : YOLO + ByteTrack, identifiants temporaires, quantification INT8.
5. **Événements** : ligne de comptage, zone interdite, maraudage ; démo courte (30 s) avec vidéo floutée.
6. **Vie privée par conception** : `SafeFrame`, filet de tête, fail-closed, rétention, exception à double validation.
7. **MLOps** : DVC, MLflow, barrière de qualité, canary, dérive.
8. **DevSecOps et menaces** : pipeline sécurisé, STRIDE, caméra piratée, patch adverse.
9. **Résultats** : tableau d'évaluation (rappel, erreur de comptage, **rappel de floutage**, FPS) et limites honnêtes.
10. **Conclusion** : proportionnalité, information du public, CNDP, perspectives.

Conseil démo : préparez une vidéo enregistrée (pas de live risqué) et un plan B (captures + `data/events.jsonl`).
