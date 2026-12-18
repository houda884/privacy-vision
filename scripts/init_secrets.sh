#!/usr/bin/env bash
# Génère .env (secrets aléatoires), comptes + ACL Mosquitto et certificats TLS (dev).
# Aucun secret n'est versionné : .env et docker/mosquitto/{passwd,certs} sont dans .gitignore.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] && { echo ".env existe déjà, abandon."; exit 1; }
r() { openssl rand -hex 24; }
EDGE_PW=$(r); API_PW=$(r)
cat > .env <<ENV
POSTGRES_PASSWORD=$(r)
GRAFANA_DB_PASSWORD=$(r)
GRAFANA_ADMIN_PASSWORD=$(r)
PV_JWT_SECRET=$(openssl rand -hex 32)
PV_EDGE_TOKEN=$(r)
PV_ADMIN_PASSWORD=$(r)
MQTT_EDGE_USER=edge
MQTT_EDGE_PASSWORD=$EDGE_PW
MQTT_API_USER=api
MQTT_API_PASSWORD=$API_PW
CAM1_SOURCE=/samples/demo.mp4
RETENTION_DAYS=14
ENV
chmod 600 .env

M=docker/mosquitto; mkdir -p $M/certs
docker run --rm -v "$PWD/$M:/c" eclipse-mosquitto:2 sh -c \
  "mosquitto_passwd -b -c /c/passwd edge '$EDGE_PW' && mosquitto_passwd -b /c/passwd api '$API_PW' && chmod 644 /c/passwd"
cat > $M/acl <<ACL
user edge
topic write privacyvision/#
user api
topic read privacyvision/#
ACL

C=$M/certs
openssl req -x509 -newkey rsa:4096 -nodes -days 825 -keyout $C/ca.key -out $C/ca.crt -subj "/CN=PrivacyVision-Dev-CA" 2>/dev/null
openssl req -newkey rsa:2048 -nodes -keyout $C/server.key -out $C/server.csr -subj "/CN=mosquitto" 2>/dev/null
openssl x509 -req -in $C/server.csr -CA $C/ca.crt -CAkey $C/ca.key -CAcreateserial -days 825 -out $C/server.crt \
  -extfile <(printf "subjectAltName=DNS:mosquitto,DNS:localhost\n") 2>/dev/null
chmod 644 $C/server.key   # lisible par l'utilisateur du conteneur ; en production : gestionnaire de secrets
rm -f $C/server.csr
echo "OK : .env, comptes MQTT et certificats générés. Lancez : docker compose up -d --build"
