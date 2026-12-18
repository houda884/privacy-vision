from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional


@dataclass
class Settings:
    jwt_secret: str
    edge_token: str
    database_url: str = "sqlite:///./data/events.db"
    admin_password: Optional[str] = None
    clips_dir: str = "data/clips"
    token_minutes: int = 60
    mqtt_host: Optional[str] = None
    mqtt_port: int = 8883
    mqtt_user: Optional[str] = None
    mqtt_password: Optional[str] = None
    mqtt_ca: Optional[str] = None
    mqtt_tls: bool = True

    @classmethod
    def from_env(cls) -> "Settings":
        e = os.environ
        for k in ("PV_JWT_SECRET", "PV_EDGE_TOKEN"):
            if not e.get(k):
                raise RuntimeError(f"variable d'environnement obligatoire manquante : {k}")
        return cls(
            jwt_secret=e["PV_JWT_SECRET"], edge_token=e["PV_EDGE_TOKEN"],
            database_url=e.get("DATABASE_URL", "sqlite:///./data/events.db"),
            admin_password=e.get("PV_ADMIN_PASSWORD"), clips_dir=e.get("CLIPS_DIR", "data/clips"),
            token_minutes=int(e.get("PV_TOKEN_MINUTES", "60")), mqtt_host=e.get("MQTT_HOST"),
            mqtt_port=int(e.get("MQTT_PORT", "8883")), mqtt_user=e.get("MQTT_USER"),
            mqtt_password=e.get("MQTT_PASSWORD"), mqtt_ca=e.get("MQTT_CA"),
            mqtt_tls=e.get("MQTT_TLS", "1") != "0",
        )
