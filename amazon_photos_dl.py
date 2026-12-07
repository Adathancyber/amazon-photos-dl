#!/usr/bin/env python3
"""
amazon-photos-dl — download everything from your Amazon Photos account.

Anyone can use it: the person running it signs in with their own Amazon login
in a browser window, and only that account's own photos and videos are
downloaded. Nothing about the sign-in is kept, so every run needs a login.

Works on macOS and Linux. Python 3.9+.

Usage:
    amazon_photos_dl.py                  # asks for your Amazon e-mail / phone
    amazon_photos_dl.py -u you@example.com
Photos go to ~/Downloads/Amazon Photos/YYYY/MM/ unless --dest is given.

NOTE: Amazon Photos has no public API. This tool uses the same private web
endpoints the photos website uses, so Amazon may change them without notice.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
import threading
import time
from pathlib import Path
from typing import Iterator, Optional

import requests

__version__ = "1.1.0"

# ----------------------------------------------------------------------------
# Regions
# ----------------------------------------------------------------------------
REGIONS = {
    "uk": "co.uk", "com": "com", "us": "com", "ca": "ca", "de": "de",
    "fr": "fr", "it": "it", "es": "es", "jp": "co.jp", "au": "com.au",
    "in": "in", "nl": "nl", "se": "se", "pl": "pl", "mx": "com.mx",
    "br": "com.br",
}

DEFAULT_DEST = "~/Downloads/Amazon Photos"
SEARCH_PAGE = 200          # max items per search request
OFFSET_CAP = 9_000         # stay under the search service's deep-paging limit
CHUNK = 1024 * 1024
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")


def log(msg: str) -> None:
    print(f"[{dt.datetime.now():%H:%M:%S}] {msg}", flush=True)


# ----------------------------------------------------------------------------
# Authentication
# ----------------------------------------------------------------------------
def _is_auth_cookie_set(cookies: dict) -> bool:
    return ("session-id" in cookies
            and any(k.startswith("ubid-") for k in cookies)
            and any(k.startswith("at-") for k in cookies))


def load_cookie_file(path: Path) -> dict:
    """Accept either a JSON dict / JSON list (browser-extension export) or a
    Netscape cookies.txt file."""
    text = path.read_text()
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return {k: str(v) for k, v in data.items()}
        return {c["name"]: c["value"] for c in data if "amazon" in c.get("domain", "amazon")}
    except json.JSONDecodeError:
        out = {}
        for line in text.splitlines():
            if line.startswith("#") or not line.strip():
                continue
            parts = line.split("\t")
            if len(parts) >= 7 and "amazon" in parts[0]:
                out[parts[5]] = parts[6]
        return out


def browser_login(user: str, tld: str, timeout_s: int = 600) -> dict:
    """Open a fresh, private Chromium window, let the person sign in on
    Amazon's own page (handles 2-step codes / CAPTCHA) and return the session
    cookies. The password is typed into Amazon's page, never into this tool.
    The temporary browser profile is deleted afterwards, so nothing persists.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise SystemExit("Playwright is required for sign-in: run ./install.sh "
                         "(or pip install playwright && playwright install chromium), "
                         "or pass --cookies FILE.")
    import tempfile
    prof = tempfile.mkdtemp(prefix="apdl-")
    os.chmod(prof, 0o700)
    try:
        return _browser_login(user, tld, prof, timeout_s, sync_playwright)
    finally:
        shutil.rmtree(prof, ignore_errors=True)


def _browser_login(user, tld, prof, timeout_s, sync_playwright) -> dict:
    photos_url = f"https://www.amazon.{tld}/photos/all"

    def grab(ctx) -> dict:
        out = {}
        for c in ctx.cookies():
            if c.get("domain", "").lstrip(".").endswith(f"amazon.{tld}"):
                out[c["name"]] = c["value"]
        return out

    with sync_playwright() as p:
        log("Opening a browser window — sign in to Amazon there "
            "(password and any 2-step code go into Amazon's page, not this tool).")
        ctx = p.chromium.launch_persistent_context(prof, headless=False, user_agent=UA,
                                                   viewport={"width": 1100, "height": 850})
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(photos_url, wait_until="domcontentloaded")
        if user:  # pre-fill the e-mail / phone if one was given
            try:
                page.wait_for_selector("#ap_email, input[name=email]", timeout=8000)
                page.fill("#ap_email, input[name=email]", user)
            except Exception:  # noqa: BLE001
                pass
        if sys.stdin.isatty():
            log("When you can see your photos in the browser, it should continue by itself. "
                "If it doesn't, press Enter here.")
        cookies = _wait_for_signin(ctx, grab, timeout_s)
        try:
            ctx.close()
        except Exception:  # noqa: BLE001
            pass
        log("Signed in.")
        return cookies


def _enter_pressed() -> bool:
    if not sys.stdin.isatty():
        return False
    import select
    r, _, _ = select.select([sys.stdin], [], [], 0)
    if r:
        sys.stdin.readline()
        return True
    return False


def _short(url: str) -> str:
    return url.split("?", 1)[0]


def _wait_for_signin(ctx, grab, timeout_s: int) -> dict:
    """Poll the browser until signed in. Uses Playwright's own wait (not
    time.sleep) so navigation events keep flowing to the script."""
    deadline = time.time() + timeout_s
    last_status = time.time()
    while time.time() < deadline:
        pages = [pg for pg in ctx.pages if not pg.is_closed()]
        if not pages:
            raise SystemExit("Browser window was closed before sign-in finished.")
        pages[-1].wait_for_timeout(1000)          # lets Playwright process events
        urls = [pg.url for pg in pages]
        cookies = grab(ctx)
        have_auth = _is_auth_cookie_set(cookies)
        on_photos = any("/photos" in u and "/ap/" not in u and "/ax/" not in u for u in urls)
        if have_auth and on_photos:
            pages[-1].wait_for_timeout(1500)
            return grab(ctx)
        if _enter_pressed():
            if have_auth:
                return cookies
            missing = [n for n, ok in (("session-id", "session-id" in cookies),
                                       ("ubid-*", any(k.startswith("ubid-") for k in cookies)),
                                       ("at-*", any(k.startswith("at-") for k in cookies)))
                       if not ok]
            log(f"Not signed in yet (missing Amazon cookies: {', '.join(missing)}). "
                "Finish signing in, then press Enter again. "
                "If your account is on a different Amazon site, rerun with --region (e.g. com).")
        if time.time() - last_status > 20:
            log(f"Still waiting for sign-in… browser is on {_short(urls[-1])}")
            last_status = time.time()
    raise SystemExit("Sign-in timed out after 10 minutes.")


# ----------------------------------------------------------------------------
# Amazon Photos client
# ----------------------------------------------------------------------------
class AmazonPhotos:
    def __init__(self, cookies: dict, tld: str, api_base: Optional[str] = None):
        if not _is_auth_cookie_set(cookies):
            raise SystemExit("Cookies are missing session-id / ubid-* / at-* — sign in again.")
        self.base = api_base or f"https://www.amazon.{tld}/drive/v1"
        self.s = requests.Session()
        self.s.cookies.update(cookies)
        self.s.headers.update({
            "User-Agent": UA,
            "x-amzn-sessionid": cookies["session-id"],
            "Accept": "application/json",
        })
        adapter = requests.adapters.HTTPAdapter(pool_connections=32, pool_maxsize=32)
        self.s.mount("https://", adapter)
        self.s.mount("http://", adapter)
        self.common = {"asset": "ALL", "tempLink": "false",
                       "resourceVersion": "V2", "ContentType": "JSON"}

    # -- low level -------------------------------------------------------
    def _get(self, path: str, params: dict | None = None, **kw) -> requests.Response:
        url = path if path.startswith("http") else f"{self.base}{path}"
        delay = 2.0
        for attempt in range(7):
            try:
                r = self.s.get(url, params=params, timeout=kw.pop("timeout", 60), **kw)
            except (requests.ConnectionError, requests.Timeout) as e:
                if attempt == 6:
                    raise
                log(f"Network error ({e.__class__.__name__}), retrying in {delay:.0f}s")
                time.sleep(delay); delay = min(delay * 2, 120)
                continue
            if r.status_code in (401, 403):
                raise PermissionError(f"Amazon refused the request ({r.status_code}). "
                                      "The session has probably expired — run again to sign in.")
            if r.status_code == 429 or r.status_code >= 500:
                wait = float(r.headers.get("Retry-After", delay))
                log(f"HTTP {r.status_code}, backing off {wait:.0f}s")
                time.sleep(wait); delay = min(delay * 2, 120)
                continue
            r.raise_for_status()
            return r
        raise RuntimeError(f"Gave up on {url}")

    # -- listing ---------------------------------------------------------
    def _search(self, filters: str, offset: int, limit: int) -> dict:
        params = {**self.common,
                  "filters": filters,
                  "limit": limit,
                  "offset": offset,
                  "lowResThumbnail": "true",
                  "searchContext": "customer",   # this customer's own items only
                  "sort": "['createdDate ASC']"}
        return self._get("/search", params).json()

    def count(self, filters: str) -> int:
        return int(self._search(filters, 0, 1).get("count", 0))

    def iter_media(self, kinds: str = "PHOTOS OR VIDEOS") -> Iterator[dict]:
        """Yield every media node. Large libraries are split into upload-date
        windows so no single query pages past the search service's limit."""
        base_filter = f"type:({kinds})"
        seen: set[str] = set()

        def window(start: dt.datetime, end: dt.datetime) -> Iterator[dict]:
            f = (f"{base_filter} AND createdDate:[{_iso(start)} TO {_iso(end)}]")
            n = self.count(f)
            if n == 0:
                return
            if n > OFFSET_CAP and (end - start) > dt.timedelta(minutes=1):
                mid = start + (end - start) / 2
                yield from window(start, mid)
                yield from window(mid + dt.timedelta(milliseconds=1), end)
                return
            yield from self._page(f, n)

        total = self.count(base_filter)
        log(f"Library reports {total:,} items")
        gen = (self._page(base_filter, total) if total <= OFFSET_CAP else
               window(dt.datetime(1990, 1, 1, tzinfo=dt.timezone.utc),
                      dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)))
        for node in gen:
            if node["id"] not in seen:
                seen.add(node["id"])
                yield node
        if len(seen) < total:
            log(f"Warning: listed {len(seen):,} of {total:,} reported items "
                "(items may have been deleted/uploaded during the run).")

    def _page(self, filters: str, n: int) -> Iterator[dict]:
        for off in range(0, n, SEARCH_PAGE):
            data = self._search(filters, off, SEARCH_PAGE).get("data", [])
            if not data:
                break
            yield from data

    # -- download --------------------------------------------------------
    def download(self, node: dict, dest: Path) -> int:
        params = {"querySuffix": "?download=true", "ownerId": node["ownerId"]}
        r = self._get(f"/nodes/{node['id']}/contentRedirection", params,
                      stream=True, allow_redirects=True, timeout=300)
        tmp = dest.with_name(dest.name + ".part")
        md5 = hashlib.md5()
        size = 0
        with open(tmp, "wb") as fh:
            for chunk in r.iter_content(CHUNK):
                fh.write(chunk); md5.update(chunk); size += len(chunk)
        expected = (node.get("contentProperties") or {}).get("md5")
        if expected and expected != md5.hexdigest():
            tmp.unlink(missing_ok=True)
            raise IOError(f"Checksum mismatch for {node.get('name')}")
        os.replace(tmp, dest)
        ts = node_datetime(node).timestamp()
        os.utime(dest, (ts, ts))
        return size


def _iso(d: dt.datetime) -> str:
    return d.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + \
        f"{d.microsecond // 1000:03d}Z"


def node_datetime(node: dict) -> dt.datetime:
    cp = node.get("contentProperties") or {}
    for raw in (cp.get("contentDate"), node.get("createdDate"), node.get("modifiedDate")):
        if raw:
            try:
                return dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
            except ValueError:
                pass
    return dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)


# ----------------------------------------------------------------------------
# Local state (resume support)
# ----------------------------------------------------------------------------
class Manifest:
    """SQLite record of what has been downloaded, so re-runs only fetch new items."""

    def __init__(self, path: Path):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.Lock()
        self.db.execute("CREATE TABLE IF NOT EXISTS done (id TEXT PRIMARY KEY, path TEXT, "
                        "size INTEGER, md5 TEXT, at TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)")
        self.db.commit()

    def claim_owner(self, owner_id: str) -> bool:
        """Tie this folder to one Amazon account. False if it belongs to another."""
        with self.lock:
            row = self.db.execute("SELECT v FROM meta WHERE k='owner'").fetchone()
            if row is None:
                self.db.execute("INSERT INTO meta VALUES ('owner', ?)", (owner_id,))
                self.db.commit()
                return True
            return row[0] == owner_id

    def has(self, node_id: str, root: Path) -> bool:
        with self.lock:
            row = self.db.execute("SELECT path FROM done WHERE id=?", (node_id,)).fetchone()
        return bool(row) and (root / row[0]).exists()

    def add(self, node: dict, rel: str, size: int) -> None:
        md5 = (node.get("contentProperties") or {}).get("md5")
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO done VALUES (?,?,?,?,?)",
                            (node["id"], rel, size, md5, dt.datetime.now().isoformat()))
            self.db.commit()

    def taken_paths(self) -> set[str]:
        with self.lock:
            return {r[0] for r in self.db.execute("SELECT path FROM done")}


SAFE = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def target_path(node: dict, layout: str, taken: set[str], lock: threading.Lock) -> str:
    name = SAFE.sub("_", node.get("name") or node["id"]).strip() or node["id"]
    if layout == "date":
        d = node_datetime(node)
        folder = f"{d:%Y}/{d:%m}"
    else:
        folder = ""
    with lock:
        rel = f"{folder}/{name}" if folder else name
        if rel in taken:
            stem, dot, ext = name.rpartition(".")
            if not dot:
                stem, ext = name, ""
            suffix = node["id"][:8]
            name2 = f"{stem}_{suffix}.{ext}" if ext else f"{stem}_{suffix}"
            rel = f"{folder}/{name2}" if folder else name2
        taken.add(rel)
    return rel


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------
def human(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} PB"


class OwnerMismatch(Exception):
    pass


def run(args: argparse.Namespace) -> int:
    tld = REGIONS[args.region]
    if args.cookies:
        cookies = load_cookie_file(Path(args.cookies).expanduser())
    else:
        user = args.user
        if user is None and sys.stdin.isatty():
            user = input("Amazon e-mail or phone (Enter to type it in the browser): ").strip()
        cookies = browser_login(user or "", tld)

    client = AmazonPhotos(cookies, tld, api_base=args.api_base)

    root = Path(args.dest).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    os.chmod(root, 0o700)
    manifest = Manifest(root / ".amazon-photos-dl.sqlite")
    log(f"Downloading your library to {root}")

    kinds = {"all": "PHOTOS OR VIDEOS", "photos": "PHOTOS", "videos": "VIDEOS"}[args.only]
    taken = manifest.taken_paths()
    path_lock = threading.Lock()
    stats = {"ok": 0, "skip": 0, "fail": 0, "bytes": 0}
    stats_lock = threading.Lock()
    failures: list[str] = []

    def work(node: dict) -> None:
        if manifest.has(node["id"], root):
            with stats_lock:
                stats["skip"] += 1
            return
        rel = target_path(node, args.layout, taken, path_lock)
        dest = root / rel
        if args.dry_run:
            print(f"would download  {rel}")
            return
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            size = client.download(node, dest)
            manifest.add(node, rel, size)
            with stats_lock:
                stats["ok"] += 1; stats["bytes"] += size
                if stats["ok"] % 50 == 0:
                    log(f"{stats['ok']:,} downloaded ({human(stats['bytes'])}), "
                        f"{stats['skip']:,} already had")
        except PermissionError:
            raise
        except Exception as e:  # noqa: BLE001
            with stats_lock:
                stats["fail"] += 1
                failures.append(f"{node.get('name')} ({node['id']}): {e}")

    try:
        with cf.ThreadPoolExecutor(max_workers=args.workers) as pool:
            pending: set[cf.Future] = set()
            owner_checked = False
            for node in client.iter_media(kinds):
                if not owner_checked:
                    if not manifest.claim_owner(node["ownerId"]):
                        raise OwnerMismatch()
                    owner_checked = True
                pending.add(pool.submit(work, node))
                if len(pending) >= args.workers * 4:
                    done, pending = cf.wait(pending, return_when=cf.FIRST_COMPLETED)
                    for f in done:
                        f.result()
            for f in cf.as_completed(pending):
                f.result()
    except PermissionError as e:
        log(str(e))
        return 2
    except OwnerMismatch:
        log(f"{root} already holds photos from a different Amazon account. "
            "Choose another folder with --dest so the libraries don't get mixed.")
        return 3
    except KeyboardInterrupt:
        log("Interrupted — run the same command again to resume.")
        return 130

    log(f"Done: {stats['ok']:,} downloaded ({human(stats['bytes'])}), "
        f"{stats['skip']:,} already present, {stats['fail']:,} failed")
    if failures:
        errfile = root / "failed.txt"
        errfile.write_text("\n".join(failures) + "\n")
        log(f"Failures listed in {errfile} — re-run to retry them.")
        return 1
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(
        prog="amazon-photos-dl",
        description="Download all photos and videos from your Amazon Photos account. "
                    "You sign in with your own Amazon login each time.")
    p.add_argument("--user", "-u", help="Your Amazon sign-in e-mail/phone, pre-filled "
                                         "on the sign-in page (optional)")
    p.add_argument("--dest", "-d", default=DEFAULT_DEST,
                   help=f"Download directory (default: {DEFAULT_DEST})")
    p.add_argument("--region", "-r", default="uk", choices=sorted(REGIONS),
                   help="Amazon site your account is on (default: uk)")
    p.add_argument("--only", choices=["all", "photos", "videos"], default="all")
    p.add_argument("--layout", choices=["date", "flat"], default="date",
                   help="date = YYYY/MM folders by date taken (default); flat = one folder")
    p.add_argument("--workers", "-w", type=int, default=6, help="Parallel downloads (default 6)")
    p.add_argument("--cookies", help="Exported cookies (JSON or cookies.txt) instead of a "
                                    "browser sign-in, for headless servers")
    p.add_argument("--dry-run", action="store_true", help="List what would be downloaded")
    p.add_argument("--api-base", help=argparse.SUPPRESS)  # testing hook
    p.add_argument("--version", action="version", version=__version__)
    args = p.parse_args(argv)
    args.workers = max(1, min(args.workers, 16))
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
