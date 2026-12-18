# Modélisation des menaces (STRIDE)

| Menace | Scénario | Mesures dans le projet | Reste à faire / risque résiduel |
|---|---|---|---|
| **S**poofing | Faux edge qui publie des événements ; vol de jeton | MQTT TLS + comptes séparés + ACL ; jeton edge comparé en temps constant ; JWT à expiration, verrouillage après 5 échecs | Certificats clients par appareil (mTLS) en production |
| **T**ampering | Modification d'un modèle ou d'une image de conteneur ; MITM sur le flux | sha256 du modèle vérifié (`pull_model.py`), signature Cosign des images et des modèles, mises à jour signées, RTSPS/SRTP/tunnel TLS | Démarrage sécurisé selon matériel |
| **R**epudiation | Consultation de clips sans trace | Journal d'audit (qui, quoi, quand, IP) pour chaque consultation ; exceptions à double validation | Export du journal vers un stockage WORM |
| **I**nformation disclosure | Fuite de visages ; accès non autorisé aux clips ; vol de l'appareil | Floutage avant écriture (typage `SafeFrame`), rétention automatique, rôles (admin sans accès vidéo), chiffrement du disque, secrets hors code | Rappel du floutage < 100 % : mesurer et rester prudent ; chiffrement disque à activer sur l'appareil |
| **D**enial of service | Saturation du flux, caméra qui ne répond plus, file d'alertes pleine | Lecture « dernière image », reconnexion backoff, file webhook bornée, métriques FPS/température | Limitation de débit sur l'API en frontal (reverse proxy) |
| **E**levation of privilege | Un opérateur crée des comptes ou lit l'audit | Matrice de permissions testée, conteneurs non root, `cap_drop: ALL`, FS lecture seule | Revue périodique des comptes |

## Scénarios spécifiques
- **Caméra piratée** : réseau isolé (VLAN / réseau Docker `internal`), mots de passe par défaut changés, authentification forte, flux chiffré. Un flux détourné ne peut pas faire écrire du non flouté (tout passe par `Anonymizer`).
- **Flux rejoué** : non couvert par le code actuel. Pistes : détection de gel (images identiques répétées), contrôle de l'horodatage caméra, SRTP/RTSPS avec protection anti-rejeu, FPS anormal surveillé dans Prometheus (`pv_fps`).
- **Vol d'appareil** : disque chiffré, aucune image brute persistée, clips floutés et à durée limitée, secrets non stockés dans l'image.
- **Attaque adverse physique** (vêtement ou patch trompant le détecteur) : risque reconnu et non éliminé. Atténuations : variantes de modèle, test sur patchs connus, alerte sur dérive de distribution, redondance (zones couvertes par 2 caméras), et ne jamais présenter le système comme infaillible.
