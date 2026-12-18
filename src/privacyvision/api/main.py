"""Service central (FastAPI) : réception des événements, statistiques, clips floutés,
rôles et journal d'audit (EF8, EF9)."""

from __future__ import annotations

import logging
import secrets
from collections import Counter, defaultdict
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from privacyvision.api import auth
from privacyvision.api.db import AuditRow, Base, EventRow, ExceptionRow, UserRow, make_engine
from privacyvision.api.schemas import EventIn, ExceptionIn, UserIn
from privacyvision.api.settings import Settings

log = logging.getLogger(__name__)


def _occurred_at(ts: float) -> datetime:
    if ts > 1e9:  # horodatage epoch (flux live) ; sinon temps vidéo -> heure de réception
        return datetime.fromtimestamp(ts, tz=timezone.utc)
    return datetime.now(timezone.utc)


def create_app(settings: Optional[Settings] = None, start_mqtt: bool = True) -> FastAPI:
    s = settings or Settings.from_env()
    if len(s.jwt_secret) < 32:
        raise RuntimeError("PV_JWT_SECRET doit contenir au moins 32 caractères")
    engine = make_engine(s.database_url)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(engine, expire_on_commit=False)
    throttle = auth.LoginThrottle()
    clips_root = Path(s.clips_dir).resolve()
    consumer = None

    def store_event(ev: EventIn) -> None:
        with SessionLocal() as db:
            db.add(EventRow(**ev.model_dump(), occurred_at=_occurred_at(ev.ts)))
            db.commit()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        nonlocal consumer
        with SessionLocal() as db:
            if s.admin_password and db.scalar(select(func.count()).select_from(UserRow)) == 0:
                auth.check_password_policy(s.admin_password)
                db.add(UserRow(username="admin", password_hash=auth.hash_password(s.admin_password), role="admin"))
                db.commit()
        if s.mqtt_host and start_mqtt:
            from privacyvision.api.mqtt_consumer import MqttConsumer

            consumer = MqttConsumer(s, store_event)
            consumer.start()
        yield
        if consumer:
            consumer.stop()

    app = FastAPI(title="Privacy Vision API", version="1.0.0", lifespan=lifespan)
    oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/login")

    def get_db():
        with SessionLocal() as db:
            yield db

    class Principal:
        def __init__(self, username: str, role: str):
            self.username, self.role = username, role

    def current_user(token: str = Depends(oauth2), db: Session = Depends(get_db)) -> Principal:
        try:
            claims = auth.decode_token(token, s.jwt_secret)
        except Exception:
            raise HTTPException(401, "jeton invalide ou expiré") from None
        user = db.get(UserRow, claims["sub"])
        if user is None or not user.active:
            raise HTTPException(401, "compte inconnu ou désactivé")
        return Principal(user.username, user.role)

    def require(perm: str):
        def dep(p: Principal = Depends(current_user)) -> Principal:
            if perm not in auth.ROLE_PERMS.get(p.role, set()):
                raise HTTPException(403, "permission insuffisante")
            return p

        return dep

    def audit(db: Session, p: Principal, action: str, resource: str, request: Request,
              detail: Optional[str] = None) -> None:
        ip = request.client.host if request.client else None
        db.add(AuditRow(at=datetime.now(timezone.utc), username=p.username, role=p.role,
                        action=action, resource=resource[:256], detail=detail, ip=ip))
        db.commit()

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    @app.post("/auth/login")
    def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
        u = form.username
        if throttle.blocked(u):
            raise HTTPException(429, "trop d'échecs, réessayez plus tard")
        user = db.get(UserRow, u)
        if user is None or not user.active or not auth.verify_password(form.password, user.password_hash):
            throttle.fail(u)
            db.add(AuditRow(at=datetime.now(timezone.utc), username=u[:64], role="-", action="login_failed",
                            resource="/auth/login", ip=request.client.host if request.client else None))
            db.commit()
            raise HTTPException(401, "identifiants incorrects")
        throttle.ok(u)
        return {"access_token": auth.create_token(user.username, user.role, s.jwt_secret, s.token_minutes),
                "token_type": "bearer"}

    # ------------------------------------------------------------- événements
    @app.post("/events", status_code=201)
    def ingest(ev: EventIn, x_edge_token: str = Header(default="")):
        if not secrets.compare_digest(x_edge_token, s.edge_token):
            raise HTTPException(401, "jeton edge invalide")
        store_event(ev)
        return {"status": "stored"}

    @app.get("/events")
    def list_events(request: Request, camera: Optional[str] = None, type: Optional[str] = None,
                    limit: int = Query(100, ge=1, le=1000), p: Principal = Depends(require("events:read")),
                    db: Session = Depends(get_db)):
        q = select(EventRow).order_by(EventRow.occurred_at.desc()).limit(limit)
        if camera:
            q = q.where(EventRow.camera_id == camera)
        if type:
            q = q.where(EventRow.type == type)
        rows = db.scalars(q).all()
        audit(db, p, "view_events", "/events", request, f"camera={camera} type={type}")
        return [{"id": r.id, "camera_id": r.camera_id, "type": r.type, "at": r.occurred_at.isoformat(),
                 "track_id": r.track_id, "zone": r.zone, "line": r.line, "duration_s": r.duration_s,
                 "clip": r.clip} for r in rows]

    @app.get("/stats/summary")
    def stats(request: Request, hours: int = Query(24, ge=1, le=24 * 30), camera: Optional[str] = None,
              p: Principal = Depends(require("stats:read")), db: Session = Depends(get_db)):
        since = datetime.now(timezone.utc) - timedelta(hours=hours)
        q = select(EventRow.type, EventRow.occurred_at).where(EventRow.occurred_at >= since)
        if camera:
            q = q.where(EventRow.camera_id == camera)
        totals: Counter = Counter()
        hourly: dict = defaultdict(Counter)
        for etype, at in db.execute(q):
            totals[etype] += 1
            at = at if at.tzinfo else at.replace(tzinfo=timezone.utc)
            hourly[at.replace(minute=0, second=0, microsecond=0).isoformat()][etype] += 1
        audit(db, p, "view_stats", "/stats/summary", request, f"hours={hours} camera={camera}")
        return {"since": since.isoformat(), "totals": dict(totals),
                "net_flow": totals["line_in"] - totals["line_out"],
                "hourly": [{"hour": h, **dict(c)} for h, c in sorted(hourly.items())]}

    # ------------------------------------------------------------------ clips
    @app.get("/clips")
    def list_clips(request: Request, p: Principal = Depends(require("clips:read")), db: Session = Depends(get_db)):
        out = []
        if clips_root.exists():
            for f in sorted(clips_root.rglob("*.mp4"), reverse=True)[:500]:
                out.append({"path": f.relative_to(clips_root).as_posix(), "size": f.stat().st_size})
        audit(db, p, "list_clips", "/clips", request)
        return out

    @app.get("/clips/{camera}/{day}/{name}")
    def get_clip(camera: str, day: str, name: str, request: Request,
                 p: Principal = Depends(require("clips:read")), db: Session = Depends(get_db)):
        target = (clips_root / camera / day / name).resolve()
        if not target.is_relative_to(clips_root) or target.suffix != ".mp4" or not target.is_file():
            raise HTTPException(404, "clip introuvable")
        audit(db, p, "view_clip", f"{camera}/{day}/{name}", request)
        return FileResponse(target, media_type="video/mp4")

    # ----------------------------------------------------------------- audit
    @app.get("/audit")
    def get_audit(limit: int = Query(200, ge=1, le=2000), username: Optional[str] = None,
                  p: Principal = Depends(require("audit:read")), db: Session = Depends(get_db)):
        q = select(AuditRow).order_by(AuditRow.at.desc()).limit(limit)
        if username:
            q = q.where(AuditRow.username == username)
        return [{"at": r.at.isoformat(), "user": r.username, "role": r.role, "action": r.action,
                 "resource": r.resource, "detail": r.detail, "ip": r.ip} for r in db.scalars(q)]

    # ----------------------------------------------- exceptions (vidéo non floutée)
    @app.post("/exceptions", status_code=201)
    def request_exception(body: ExceptionIn, request: Request, p: Principal = Depends(require("exceptions:create")),
                          db: Session = Depends(get_db)):
        row = ExceptionRow(requester=p.username, camera_id=body.camera_id, reason=body.reason,
                           created_at=datetime.now(timezone.utc))
        db.add(row)
        db.commit()
        audit(db, p, "exception_requested", f"exception/{row.id}", request, body.camera_id)
        return {"id": row.id, "status": row.status}

    @app.get("/exceptions")
    def list_exceptions(p: Principal = Depends(require("exceptions:read")), db: Session = Depends(get_db)):
        return [{"id": r.id, "requester": r.requester, "camera_id": r.camera_id, "reason": r.reason,
                 "status": r.status, "approver": r.approver,
                 "expires_at": r.expires_at.isoformat() if r.expires_at else None}
                for r in db.scalars(select(ExceptionRow).order_by(ExceptionRow.id.desc()))]

    def _decide(exc_id: int, status: str, request: Request, p: Principal, db: Session):
        row = db.get(ExceptionRow, exc_id)
        if row is None or row.status != "pending":
            raise HTTPException(404, "demande introuvable ou déjà traitée")
        if row.requester == p.username:
            raise HTTPException(403, "double validation : le demandeur ne peut pas approuver")
        now = datetime.now(timezone.utc)
        row.status, row.approver, row.decided_at = status, p.username, now
        if status == "approved":
            row.expires_at = now + timedelta(hours=4)
        db.commit()
        audit(db, p, f"exception_{status}", f"exception/{exc_id}", request)
        return {"id": row.id, "status": row.status, "expires_at": row.expires_at.isoformat() if row.expires_at else None}

    @app.post("/exceptions/{exc_id}/approve")
    def approve(exc_id: int, request: Request, p: Principal = Depends(require("exceptions:decide")),
                db: Session = Depends(get_db)):
        return _decide(exc_id, "approved", request, p, db)

    @app.post("/exceptions/{exc_id}/reject")
    def reject(exc_id: int, request: Request, p: Principal = Depends(require("exceptions:decide")),
               db: Session = Depends(get_db)):
        return _decide(exc_id, "rejected", request, p, db)

    # ----------------------------------------------------------------- comptes
    @app.post("/users", status_code=201)
    def create_user(body: UserIn, request: Request, p: Principal = Depends(require("users:manage")),
                    db: Session = Depends(get_db)):
        if db.get(UserRow, body.username):
            raise HTTPException(409, "utilisateur existant")
        db.add(UserRow(username=body.username, password_hash=auth.hash_password(body.password), role=body.role))
        db.commit()
        audit(db, p, "user_created", f"user/{body.username}", request, body.role)
        return {"username": body.username, "role": body.role}

    @app.get("/users")
    def users(p: Principal = Depends(require("users:manage")), db: Session = Depends(get_db)):
        return [{"username": u.username, "role": u.role, "active": bool(u.active)} for u in db.scalars(select(UserRow))]

    return app
