import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from privacyvision.api.main import create_app  # noqa: E402
from privacyvision.api.settings import Settings  # noqa: E402

PW = "Str0ng-passw0rd!"
EDGE = {"X-Edge-Token": "e" * 24}


@pytest.fixture
def client(tmp_path):
    s = Settings(jwt_secret="j" * 40, edge_token="e" * 24, database_url="sqlite://",
                 admin_password=PW, clips_dir=str(tmp_path / "clips"))
    clips = tmp_path / "clips" / "cam1" / "20260101"
    clips.mkdir(parents=True)
    (clips / "a.mp4").write_bytes(b"fakevideo")
    (tmp_path / "secret.mp4").write_bytes(b"outside")
    with TestClient(create_app(s, start_mqtt=False)) as c:
        yield c


def login(c, user, pw=PW):
    r = c.post("/auth/login", data={"username": user, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def mkuser(c, admin, name, role):
    r = c.post("/users", json={"username": name, "password": PW, "role": role}, headers=admin)
    assert r.status_code == 201, r.text


def test_requires_auth_and_edge_token(client):
    assert client.get("/events").status_code == 401
    ev = {"type": "intrusion", "camera_id": "cam1", "ts": 1.0}
    assert client.post("/events", json=ev).status_code == 401
    assert client.post("/events", json=ev, headers={"X-Edge-Token": "bad"}).status_code == 401
    assert client.post("/events", json=ev, headers=EDGE).status_code == 201


def test_event_schema_rejects_free_fields(client):
    ev = {"type": "intrusion", "camera_id": "cam1", "ts": 1.0, "face_embedding": [0.1]}
    assert client.post("/events", json=ev, headers=EDGE).status_code == 422


def test_roles_stats_and_audit(client):
    admin = login(client, "admin")
    for n, r in [("oper", "operator"), ("dpo1", "dpo")]:
        mkuser(client, admin, n, r)
    for t in ("line_in", "line_in", "line_out", "intrusion"):
        client.post("/events", json={"type": t, "camera_id": "cam1", "ts": 1.0}, headers=EDGE)
    op, dpo = login(client, "oper"), login(client, "dpo1")
    assert client.get("/audit", headers=op).status_code == 403  # opérateur : pas d'audit
    assert client.post("/users", json={"username": "x" * 4, "password": PW, "role": "admin"}, headers=op).status_code == 403
    st = client.get("/stats/summary", headers=op).json()
    assert st["totals"]["line_in"] == 2 and st["net_flow"] == 1
    assert len(client.get("/events?type=intrusion", headers=op).json()) == 1
    assert client.get("/clips/cam1/20260101/a.mp4", headers=op).status_code == 200
    log = client.get("/audit", headers=dpo).json()
    actions = {(e["user"], e["action"]) for e in log}
    assert {("oper", "view_stats"), ("oper", "view_events"), ("oper", "view_clip")} <= actions
    assert client.get("/clips", headers=admin).status_code == 403  # admin : pas de vidéo


def test_clip_path_traversal_blocked(client):
    admin = login(client, "admin")
    mkuser(client, admin, "oper", "operator")
    op = login(client, "oper")
    for p in ("/clips/cam1/20260101/..%2F..%2F..%2Fsecret.mp4", "/clips/cam1/..%2F../secret.mp4",
              "/clips/cam1/20260101/a.txt"):
        assert client.get(p, headers=op).status_code in (404, 422)


def test_exception_dual_control(client):
    admin = login(client, "admin")
    mkuser(client, admin, "secu", "security")
    mkuser(client, admin, "dpo1", "dpo")
    sec, dpo = login(client, "secu"), login(client, "dpo1")
    body = {"camera_id": "cam1", "reason": "Enquête sur un incident déclaré le 12/01, ticket 4521"}
    assert client.post("/exceptions", json={**body, "reason": "court"}, headers=sec).status_code == 422
    eid = client.post("/exceptions", json=body, headers=sec).json()["id"]
    assert client.post(f"/exceptions/{eid}/approve", headers=sec).status_code == 403
    r = client.post(f"/exceptions/{eid}/approve", headers=dpo)
    assert r.status_code == 200 and r.json()["status"] == "approved" and r.json()["expires_at"]
    assert client.post(f"/exceptions/{eid}/approve", headers=dpo).status_code == 404


def test_login_lockout_and_bad_token(client):
    for _ in range(5):
        assert client.post("/auth/login", data={"username": "admin", "password": "nope-nope-nope"}).status_code == 401
    assert client.post("/auth/login", data={"username": "admin", "password": PW}).status_code == 429
    assert client.get("/events", headers={"Authorization": "Bearer abc.def.ghi"}).status_code == 401
