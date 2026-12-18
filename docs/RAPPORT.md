# Rapport : Projet 6, analyse de vidéosurveillance respectueuse de la vie privée

Plan conseillé (adaptez les « __ » à vos résultats) :

1. **Introduction** : contexte, risques de la surveillance, objectif et périmètre (inclus / exclus).
2. **État de l'art court** : YOLO, ByteTrack, floutage de visages (YuNet), vie privée par conception, loi 09-08 / CNDP.
3. **Architecture** : schéma (`docs/ARCHITECTURE.md`), choix et justifications, flux de données, ce qui est stocké et ce qui ne l'est pas.
4. **Réalisation** : détection/suivi, moteur d'événements (formules : franchissement de segment, point dans polygone, durée de présence), floutage et garanties (`SafeFrame`, fail-closed), clips et rétention, API et rôles.
5. **MLOps** : données et DVC, expériences MLflow, quantification INT8, registre et alias canary/production, barrière de qualité, supervision et dérive.
6. **DevSecOps** : analyse de code, dépendances, conteneurs signés, SBOM, réseau isolé, STRIDE (`docs/STRIDE.md`).
7. **Évaluation** : tableau de `docs/EVALUATION.md` rempli, courbes précision/vitesse fp32 vs INT8, erreurs de comptage, **rappel de floutage**, FPS/latence sur votre PC (préciser le matériel et le fait qu'aucun Jetson n'a été utilisé).
8. **Analyse d'impact** : résumé de `docs/PIA.md`.
9. **Discussion et limites** : biais, faux sentiment de sécurité, proportionnalité, information du public, CNDP, attaques adverses, ce qui n'a pas été fait (plaques marocaines si le jeu manque, test sur matériel edge réel).
10. **Conclusion et perspectives**.

Annexes : fiche modèle, configuration, commandes de reproduction (`dvc repro`, `docker compose`), traçabilité EF/ENF (tableau du README).
