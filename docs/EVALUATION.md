# Protocole d'évaluation

Remplissez les colonnes « Résultat » avec vos mesures. Les objectifs sont ceux du cahier (indicatifs).

| Axe | Métrique | Commande | Objectif | Résultat |
|---|---|---|---|---|
| Détection | mAP50, rappel, précision (jour / nuit / foule) | `python mlops/evaluate.py --weights ... --variant fp32` | rappel > 90 % | |
| Quantification | fp32 vs INT8 : précision contre vitesse | `evaluate.py` sur `model_fp32.onnx` et `model_int8.onnx` (MLflow) | perte mAP < 2 pts | |
| Suivi | MOTA, IDF1 (objectif = comptage, pas l'identité) | `py-motmetrics` / TrackEval sur MOT17 | indicatif | |
| Comptage | erreur de comptage | `python mlops/eval_events.py` (simulé) + vidéos jouées | < 10 % | simulé : voir `reports/events.json` |
| Intrusion / maraudage | rappel, fausses alertes | idem | rappel ≈ 100 %, 0 fausse | |
| **Floutage** | **rappel de masquage visages/plaques** | `python mlops/eval_blur.py --images ... --labels ...` | **≥ 98 %** | |
| Edge | FPS, latence p95, CPU, température, mémoire | `evaluate.py` + Prometheus | 10-15 FPS, alerte < 2 s | |
| Dérive | KS sur nb détections, confiance, taille, luminosité | `python mlops/monitor_drift.py` | alerte si p < 0,01 | |

## Déjà vérifié automatiquement (CI)
- 46 tests : géométrie, lignes, zones, maraudage, nettoyage d'état, config, floutage (y compris panne détecteur), rétention, API (rôles, audit, double validation, traversée de chemin, verrouillage), intégration vidéo → clip flouté.
- Scénarios simulés (20 graines, bruit 1,5 px) : erreur de comptage < 10 %, intrusions et maraudages détectés sans fausse alerte.

## Limites à discuter (rapport)
Biais de détection (carnation, vêtements, enfants, fauteuils roulants, éclairage), faux sentiment de sécurité, proportionnalité de la surveillance, information du public (affichage), déclaration/autorisation CNDP, attaques physiques adverses (patch, vêtement), rappel du floutage sur visages de profil, masqués, petits ou en mouvement.
