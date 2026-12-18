"""Ligne de commande : run | purge | check-config."""

from __future__ import annotations

import argparse
import json
import logging
import signal
import sys

from privacyvision.config import ConfigError, load_config
from privacyvision.storage import purge_expired


def main(argv: list | None = None) -> int:
    ap = argparse.ArgumentParser(prog="privacyvision")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="lancer l'analyse d'une caméra")
    r.add_argument("--config", required=True)
    r.add_argument("--camera", help="identifiant de caméra (défaut : la première)")
    r.add_argument("--source", help="remplace la source (fichier ou URL RTSP)")
    r.add_argument("--display", action="store_true", help="fenêtre (image FLOUTÉE uniquement)")
    r.add_argument("--output", help="écrit une vidéo annotée et floutée")
    r.add_argument("--max-frames", type=int)
    r.add_argument("--loop", action="store_true", help="relit le fichier en boucle")
    r.add_argument("-v", "--verbose", action="store_true")
    p = sub.add_parser("purge", help="supprimer les clips expirés")
    p.add_argument("--config", required=True)
    c = sub.add_parser("check-config", help="valider la configuration")
    c.add_argument("--config", required=True)
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.DEBUG if getattr(args, "verbose", False) else logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    try:
        app = load_config(args.config)
    except (ConfigError, OSError) as exc:
        print(f"Configuration invalide : {exc}", file=sys.stderr)
        return 2

    if args.cmd == "check-config":
        print(f"OK : {len(app.cameras)} caméra(s), rétention {app.privacy.retention_days} j")
        return 0
    if args.cmd == "purge":
        n = purge_expired(app.privacy.clips_dir, int(app.privacy.retention_days))
        print(f"{n} fichier(s) supprimé(s)")
        return 0

    from privacyvision.pipeline import build_pipeline

    pipe = build_pipeline(app, app.camera(args.camera), source_override=args.source,
                          display=args.display, output=args.output, loop=args.loop)
    signal.signal(signal.SIGTERM, lambda *_: pipe.stop())
    signal.signal(signal.SIGINT, lambda *_: pipe.stop())
    summary = pipe.run(max_frames=args.max_frames)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0
