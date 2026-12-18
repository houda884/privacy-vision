# Données et règles

| Besoin | Jeu / source | Remarques de licence (à vérifier) |
|---|---|---|
| Personnes | COCO (classe person), CrowdHuman, ou YOLO pré-entraîné + ajustement | COCO : annotations CC-BY 4.0, images Flickr sous licences variées ; CrowdHuman : usage académique, vérifier |
| Suivi / comptage | MOT17, MOT20 | Usage recherche/non commercial |
| Visages | WIDER FACE (`scripts/convert_widerface.py`) | Usage recherche |
| Plaques | jeux ouverts + **petit jeu annoté localement** (plaques marocaines : chiffres arabes occidentaux, lettre, n° de préfecture) | Filmer sur voie privée avec autorisation ; flouter ou retirer tout visage |
| Scénarios | `src/privacyvision/simulate.py` (trajectoires) ; vidéos jouées par des volontaires **consentants** | Consentement écrit conservé hors dépôt |
| Augmentation | faible luminosité, bruit, pluie simulée, flou de mouvement (Albumentations ou `yolo train` natif) | |

## Règle d'or (appliquée par `.gitignore`, pre-commit et revue)
**Aucune vidéo ni image brute de personnes identifiables dans le dépôt.** Les données sont suivies par DVC (remote privé chiffré),
jamais par Git. Les images de calibrage INT8 (`data/calib`) ne doivent pas contenir de visages identifiables (ou être floutées).

## Obtenir une vidéo de démonstration
- Vidéo libre de droits (ex. séquences MOT17 publiques ou vidéos CC0 de piétons) → `samples/demo.mp4`.
- Ou filmez avec accord des personnes. Vérifiez toujours la licence avant de redistribuer.
- `python scripts/make_demo_video.py` crée une vidéo **synthétique** (bonshommes) : utile pour tester la lecture, le floutage de zone de tête et l'enregistrement sans personne réelle, mais YOLO ne détectera pas ces silhouettes.

## Format du jeu de personnes (YOLO)
```
data/person/{images,labels}/{train,val,test}   +   data/person/data.yaml (names: {0: person})
```
Le jeu `test` est **fixe** : il sert à la barrière de qualité (ne jamais l'utiliser pour entraîner).
