# Analyse d'impact sur la vie privée (PIA) – Privacy Vision

> Document de travail pour le projet « Projet 6 : Analyse de vidéosurveillance respectueuse de la vie privée ».
> Ce n'est **pas** un avis juridique : à faire valider par le DPO et à adapter aux exigences en vigueur
> (loi n° 09-08 relative à la protection des personnes physiques à l'égard du traitement des données à caractère personnel,
> et délibérations de la CNDP sur la vidéosurveillance : déclaration ou autorisation selon le cas).

## 1. Description du traitement
- **Site / caméras** : 1 caméra simulée sur PC edge local (flux `samples/demo.mp4`, 1920×1080, 8 s bouclé).
- **Responsable du traitement** : Équipe projet Privacy Vision (cadre académique).
- **DPO** : à désigner dans le cadre d'un déploiement réel.
- **Finalités** (déterminées, explicites) :
  1. comptage et mesure d'affluence (ligne de comptage) ;
  2. détection d'intrusion dans une zone interdite ;
  3. détection de présence prolongée (maraudage).
- **Finalités exclues** : identification, suivi nominatif, reconnaissance faciale, analyse comportementale, usage commercial ou RH.
- **Base de légitimité** : intérêt légitime (sécurité des biens et des personnes) – à qualifier avec le DPO en contexte réel.

## 2. Données traitées

| Donnée | Traitée | Conservée | Durée |
|---|---|---|---|
| Image vidéo brute | Oui, en mémoire, image par image | **Non** (jamais écrite sur disque) | 0 |
| Visages, plaques | Détectés puis masqués (flou gaussien / pixellisation) | **Non** ; aucune donnée biométrique, aucun gabarit | 0 |
| Clips d'événement **floutés** | Oui | Oui, uniquement sur événement (intrusion, maraudage) | 14 j (`privacy.retention_days`, plage 7–30 j), purge automatique |
| Métadonnées d'événement (type, caméra, heure, zone/ligne, identifiant de piste temporaire) | Oui | Oui (PostgreSQL / `events.jsonl`) | 12 mois (agrégé) |
| Journal d'audit (compte, rôle, action, ressource, IP) | Oui | Oui (`GET /audit`) | 12 mois |

## 3. Nécessité et proportionnalité
- **Minimisation** : pas d'enregistrement continu ; floutage systématique avant écriture ; identifiants de piste sans lien avec une identité ; agrégation pour les statistiques ; aucune reconnaissance faciale dans le code.
- **Alternatives étudiées** : capteurs de comptage sans image (infrarouge, radar), caméras avec champ de vue restreint, masquage de zones privées.
- **Justification de la vidéo-analyse** : localisation spatiale nécessaire pour distinguer intrusion, maraudage et comptage de ligne ; les capteurs IR/radar ne fournissent pas cette sémantique.
- **Limitation de l'angle** : exclure les zones sans rapport (voie publique, zones de repos, sanitaires interdits).

## 4. Information des personnes
Affichage visible à l'entrée de la zone filmée (finalités, responsable, durée de conservation, droit d'accès, contact DPO). Mention dans le règlement intérieur si lieu de travail ; information des représentants du personnel le cas échéant.

## 5. Mesures de sécurité (techniques et organisationnelles)

| Risque | Mesure |
|---|---|
| Fuite de visages | Floutage avant écriture (`SafeFrame`), filet « zone de tête » (`always_blur_head: true`), fail-closed, rappel de floutage mesuré (`blur_failures: 0`) |
| Accès abusif aux clips | RBAC (`operator`, `security`, `dpo`, `admin`), séparation des tâches, journal d'audit, procédure d'exception à double validation (`security` demande, `dpo` décide) et durée limitée |
| Conservation excessive | Purge automatique (`privacy.retention_days`), contrôle par le DPO |
| Interception | MQTT TLSv1.3 + ACL, réseau Docker `backend` isolé, secrets hors code (`.env`), conteneurs `read_only`, `cap_drop: ALL`, `no-new-privileges` |
| Détournement de finalité | Pas de reconnaissance faciale dans le code ; schéma d'événement strict ; revue du DPO avant tout changement de finalité |
| Erreurs / biais | Évaluation par conditions, supervision humaine des alertes, aucune décision automatique sur une personne |

## 6. Droits des personnes
Accès, opposition, effacement : traités via le DPO. Comme aucune donnée n'est indexée par identité, la réponse repose sur la date, l'heure et la caméra. Les clips étant floutés, l'identification a posteriori est volontairement impossible ; le préciser aux personnes.

## 7. Risques résiduels et décision
- **Risques résiduels** : floutage imparfait sur visages de profil, très petits, masqués ou en mouvement rapide ; contournement physique du détecteur (patch, vêtement) ; faux sentiment de sécurité ; plaques non floutées tant que `privacy.plate_model` n'est pas entraîné.
- **Décision** : accepter avec application stricte du floutage avant stockage (`SafeFrame`) et double validation des exceptions.
- **Revue prévue** : au moins annuelle, et à chaque changement de caméra ou de modèle.
- **Démarches CNDP** : cadre académique (simulation) ; déclaration/autorisation CNDP obligatoire avant tout déploiement réel (loi 09-08).

## 8. Correspondance avec le cahier des charges (Projet 6)
- EF1 ingestion RTSP/fichier + reconnexion : `src/privacyvision/ingest.py`.
- EF2–EF3 détection + suivi sans identité : `detect.py` (YOLOv8n + ByteTrack).
- EF4–EF5 zones, lignes, événements : `configs/cameras.yaml`, `events.py`.
- EF6 floutage avant stockage : `blur.py` (`SafeFrame`, fail-closed).
- EF7 clips d'événements + rétention : `storage.py`, `purge`.
- EF8 alertes + statistiques : `alerts.py` (MQTT TLS), API FastAPI, Prometheus/Grafana.
- EF9 rôles + journal d'audit + exceptions double validation : `api/auth.py`, `api/main.py`.
