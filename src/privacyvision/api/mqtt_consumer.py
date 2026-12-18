"""Abonné MQTT : reçoit les événements de l'edge et les enregistre."""

from __future__ import annotations

import json
import logging
from typing import Callable

from pydantic import ValidationError

from privacyvision.api.schemas import EventIn

log = logging.getLogger(__name__)


class MqttConsumer:
    def __init__(self, settings, store: Callable[[EventIn], None]):
        import paho.mqtt.client as mqtt

        self.store = store
        try:
            self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="pv-api")
        except AttributeError:
            self.client = mqtt.Client(client_id="pv-api")
        if settings.mqtt_user:
            self.client.username_pw_set(settings.mqtt_user, settings.mqtt_password)
        if settings.mqtt_tls:
            self.client.tls_set(ca_certs=settings.mqtt_ca or None)
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.reconnect_delay_set(1, 30)
        self.client.connect_async(settings.mqtt_host, settings.mqtt_port, keepalive=30)

    def _on_connect(self, client, userdata, flags, reason_code, properties=None):
        log.info("MQTT connecté (%s)", reason_code)
        client.subscribe("privacyvision/+/events", qos=1)

    def _on_message(self, client, userdata, msg):
        try:
            self.store(EventIn(**json.loads(msg.payload)))
        except (ValueError, ValidationError) as exc:
            log.warning("message MQTT rejeté : %s", exc)

    def start(self) -> None:
        self.client.loop_start()

    def stop(self) -> None:
        self.client.loop_stop()
        self.client.disconnect()
