"""Alertes temps réel (EF8) : MQTT (TLS), webhook, journal, fichier JSONL.

Les messages ne contiennent que des métadonnées sans identité (type, caméra,
horodatage, identifiant de piste temporaire, zone/ligne).
"""

from __future__ import annotations

import json
import logging
import os
import queue
import threading
import urllib.request
from pathlib import Path
from typing import Optional
from urllib.parse import urlsplit

log = logging.getLogger("privacyvision.alerts")


class LogSink:
    def send(self, kind: str, payload: dict) -> None:
        if kind == "events":
            log.info("EVENT %s", json.dumps(payload, ensure_ascii=False))

    def close(self) -> None:
        pass


class JsonlSink:
    def __init__(self, path: str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def send(self, kind: str, payload: dict) -> None:
        with self._lock, open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"kind": kind, **payload}, ensure_ascii=False) + "\n")

    def close(self) -> None:
        pass


class WebhookSink:
    """POST JSON dans un thread dédié : n'allonge pas la latence du pipeline."""

    def __init__(self, url: str, token: Optional[str] = None, timeout_s: float = 2.0):
        if urlsplit(url).scheme not in {"http", "https"}:
            raise ValueError("webhook : schéma http(s) requis")
        self.url, self.token, self.timeout = url, token, timeout_s
        self._q: queue.Queue = queue.Queue(maxsize=1000)
        self._t = threading.Thread(target=self._run, daemon=True, name="webhook")
        self._t.start()

    def send(self, kind: str, payload: dict) -> None:
        if kind != "events":
            return
        try:
            self._q.put_nowait(payload)
        except queue.Full:
            log.warning("file webhook pleine : alerte perdue")

    def _run(self) -> None:
        while True:
            item = self._q.get()
            if item is None:
                return
            headers = {"Content-Type": "application/json"}
            if self.token:
                headers["Authorization"] = f"Bearer {self.token}"
            req = urllib.request.Request(self.url, json.dumps(item).encode(), headers, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=self.timeout):  # nosec B310
                    pass
            except Exception as exc:
                log.warning("webhook en échec : %s", exc)

    def close(self) -> None:
        self._q.put(None)
        self._t.join(timeout=3)


class MqttSink:
    def __init__(self, host: str, port: int = 8883, topic_prefix: str = "privacyvision",
                 username: Optional[str] = None, password: Optional[str] = None,
                 ca_certs: Optional[str] = None, certfile: Optional[str] = None,
                 keyfile: Optional[str] = None, tls: bool = True, client_id: str = "pv-edge"):
        import paho.mqtt.client as mqtt

        try:
            self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
        except AttributeError:  # paho-mqtt 1.x
            self.client = mqtt.Client(client_id=client_id)
        if username:
            self.client.username_pw_set(username, password)
        if tls:
            self.client.tls_set(ca_certs=ca_certs or None, certfile=certfile or None, keyfile=keyfile or None)
        self.prefix = topic_prefix
        self.client.reconnect_delay_set(1, 30)
        self.client.connect_async(host, int(port), keepalive=30)
        self.client.loop_start()

    def send(self, kind: str, payload: dict) -> None:
        cam = payload.get("camera_id", "unknown")
        self.client.publish(f"{self.prefix}/{cam}/{kind}", json.dumps(payload), qos=1)

    def close(self) -> None:
        self.client.loop_stop()
        self.client.disconnect()


class MultiSink:
    def __init__(self, sinks: list):
        self.sinks = sinks

    def send(self, kind: str, payload: dict) -> None:
        for s in self.sinks:
            try:
                s.send(kind, payload)
            except Exception as exc:  # une destination en panne ne bloque pas les autres
                log.warning("sink %s en échec : %s", type(s).__name__, exc)

    def close(self) -> None:
        for s in self.sinks:
            try:
                s.close()
            except Exception:  # nosec B110
                pass


def build_sinks(cfg) -> MultiSink:
    sinks: list = []
    if cfg.log:
        sinks.append(LogSink())
    if cfg.jsonl:
        sinks.append(JsonlSink(cfg.jsonl))
    if cfg.mqtt:
        sinks.append(MqttSink(**cfg.mqtt))
    if cfg.webhook:
        w = dict(cfg.webhook)
        w.setdefault("token", os.environ.get("WEBHOOK_TOKEN"))
        sinks.append(WebhookSink(**w))
    return MultiSink(sinks)
