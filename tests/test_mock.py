"""End-to-end test against a local mock of the Amazon Photos web API."""
import hashlib
import http.server
import json
import re
import sqlite3
import threading
import urllib.parse
from pathlib import Path

import pytest

import amazon_photos_dl as apd

COOKIES = {"session-id": "123-456", "ubid-acbuk": "u", "at-acbuk": "tok"}


def make_nodes(n, owner="OWNER_A"):
    nodes = []
    for i in range(n):
        body = f"photo-{i}".encode()
        nodes.append({
            "id": f"node{i:05d}abcdef", "ownerId": owner,
            # deliberate name collision for i in 0,1
            "name": "IMG_0001.jpg" if i < 2 else f"IMG_{i:04d}.jpg",
            "createdDate": f"2021-0{1 + i % 9}-15T10:00:00.000Z",
            "contentProperties": {"md5": hashlib.md5(body).hexdigest(),
                                  "contentDate": f"2020-0{1 + i % 9}-10T08:00:00.000Z"},
            "_body": body,
        })
    return nodes


class Handler(http.server.BaseHTTPRequestHandler):
    nodes = []
    seen_headers = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        Handler.seen_headers.append(dict(self.headers))
        if "tok" not in self.headers.get("Cookie", ""):
            self.send_response(401); self.end_headers(); return
        if u.path == "/drive/v1/search":
            assert q["searchContext"] == "customer"
            items = Handler.nodes
            m = re.search(r"createdDate:\[(\S+) TO (\S+)\]", q["filters"])
            if m:
                lo, hi = m.groups()
                items = [n for n in items if lo <= n["createdDate"] <= hi]
            off, lim = int(q["offset"]), int(q["limit"])
            page = [{k: v for k, v in n.items() if k != "_body"} for n in items[off:off + lim]]
            body = json.dumps({"count": len(items), "data": page}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers(); self.wfile.write(body); return
        m = re.match(r"/drive/v1/nodes/(\w+)/contentRedirection", u.path)
        if m:
            node = next(n for n in Handler.nodes if n["id"] == m.group(1))
            assert q["ownerId"] == node["ownerId"]
            self.send_response(302)
            self.send_header("Location", f"/content/{node['id']}")
            self.end_headers(); return
        m = re.match(r"/content/(\w+)", u.path)
        if m:
            node = next(n for n in Handler.nodes if n["id"] == m.group(1))
            self.send_response(200)
            self.send_header("Content-Length", str(len(node["_body"])))
            self.end_headers(); self.wfile.write(node["_body"]); return
        self.send_response(404); self.end_headers()


@pytest.fixture
def server():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True); t.start()
    yield f"http://127.0.0.1:{srv.server_port}/drive/v1"
    srv.shutdown()


@pytest.fixture
def cookiefile(tmp_path):
    f = tmp_path / "c.json"; f.write_text(json.dumps(COOKIES)); return f


def run(base, cookiefile, dest, *extra):
    return apd.main(["--cookies", str(cookiefile),
                     "--dest", str(dest), "--api-base", base, *extra])


def test_full_download_and_resume(server, cookiefile, tmp_path):
    Handler.nodes = make_nodes(450)
    dest = tmp_path / "out"
    assert run(server, cookiefile, dest) == 0
    root = dest
    files = [p for p in root.rglob("*.jpg")]
    assert len(files) == 450
    # date layout uses date taken
    assert (root / "2020" / "01").is_dir()
    # name collision handled
    assert len(list(root.rglob("IMG_0001*.jpg"))) == 2
    # content correct
    db = sqlite3.connect(root / ".amazon-photos-dl.sqlite")
    assert db.execute("select count(*) from done").fetchone()[0] == 450
    # session header sent
    assert Handler.seen_headers[-1].get("x-amzn-sessionid") == "123-456"

    # resume: add 10 new items, only those are fetched
    Handler.nodes = Handler.nodes + make_nodes(460)[450:]
    before = len(Handler.seen_headers)
    assert run(server, cookiefile, dest) == 0
    assert len(list(root.rglob("*.jpg"))) == 460
    content_hits = len(Handler.seen_headers) - before
    assert content_hits < 40  # listing + 10 downloads, not 460


def test_large_library_split_by_date(server, cookiefile, tmp_path, monkeypatch):
    monkeypatch.setattr(apd, "OFFSET_CAP", 100)
    Handler.nodes = make_nodes(450)
    dest = tmp_path / "out"
    assert run(server, cookiefile, dest, "--layout", "flat") == 0
    assert len(list(dest.glob("*.jpg"))) == 450


def test_checksum_mismatch_reported(server, cookiefile, tmp_path):
    Handler.nodes = make_nodes(5)
    Handler.nodes[3]["contentProperties"]["md5"] = "0" * 32
    dest = tmp_path / "out"
    assert run(server, cookiefile, dest) == 1
    assert "Checksum" in (dest / "failed.txt").read_text()
    assert not list(dest.rglob("*.part"))


def test_expired_session(server, tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({**COOKIES, "at-acbuk": "expired"}))
    Handler.nodes = make_nodes(3)
    assert run(server, bad, tmp_path / "o") == 2


def test_netscape_cookie_file(tmp_path):
    f = tmp_path / "cookies.txt"
    f.write_text("# Netscape\n" + "\n".join(
        f".amazon.co.uk\tTRUE\t/\tTRUE\t0\t{k}\t{v}" for k, v in COOKIES.items()))
    assert apd.load_cookie_file(f) == COOKIES


def test_browser_signin_every_run(server, tmp_path, monkeypatch):
    Handler.nodes = make_nodes(5)
    calls = []
    monkeypatch.setattr(apd, "browser_login",
                        lambda user, tld, **k: calls.append(user) or dict(COOKIES))
    args = ["-u", "me@example.com", "--dest", str(tmp_path), "--api-base", server]
    assert apd.main(args) == 0 and apd.main(args) == 0
    assert calls == ["me@example.com", "me@example.com"]   # login required each run
    assert len(list(tmp_path.rglob("*.jpg"))) == 5


def test_other_account_cannot_mix_into_folder(server, cookiefile, tmp_path):
    Handler.nodes = make_nodes(3, owner="OWNER_A")
    assert run(server, cookiefile, tmp_path) == 0
    Handler.nodes = make_nodes(3, owner="OWNER_B")
    assert run(server, cookiefile, tmp_path) == 3
    assert run(server, cookiefile, tmp_path / "other") == 0


def test_temp_browser_profile_deleted(monkeypatch):
    import os
    seen = {}
    def fake(user, tld, prof, t, sp):
        seen["p"] = prof; assert os.path.isdir(prof); return {}
    monkeypatch.setattr(apd, "_browser_login", fake)
    apd.browser_login("me@example.com", "co.uk")
    assert not os.path.exists(seen["p"])


def test_default_destination_is_downloads():
    assert apd.DEFAULT_DEST == "~/Downloads/Amazon Photos"
