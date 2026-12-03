"""Private dashboard and recurring shop order discovery. Run behind HTTPS."""
import base64
import hmac
import json
import os
import sqlite3
import threading
from functools import cache
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from eleme import SyncError, configured_client

ROOT = Path(__file__).resolve().parent
CHINA = timezone(timedelta(hours=8))
WEB = {"/": ("index.html", "text/html"), "/index.html": ("index.html", "text/html"),
       "/app.js": ("app.js", "text/javascript"), "/data.js": ("data.js", "text/javascript"),
       "/style.css": ("style.css", "text/css")}
DATABASE = Path(os.environ.get("HEDIAN_DATA", str(Path.cwd() / ".private"))) / "orders.sqlite3"


def initialize():
    DATABASE.parent.mkdir(mode=0o777 if os.name == "nt" else 0o700, parents=True, exist_ok=True)
    with sqlite3.connect(DATABASE) as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS orders(
                shop TEXT, name TEXT, order_id TEXT, day TEXT, PRIMARY KEY(shop,order_id));
            CREATE TABLE IF NOT EXISTS sync(
                shop TEXT PRIMARY KEY, ok TEXT, error TEXT);
            CREATE TABLE IF NOT EXISTS progress(
                shop TEXT PRIMARY KEY, name TEXT NOT NULL, next_day TEXT NOT NULL,
                attempted TEXT, live_read TEXT);
        """)
        fields = {row[1] for row in db.execute("PRAGMA table_info(orders)")}
        for column, kind in [("paid","INTEGER"),("status","TEXT"),("refund_status","TEXT")]:
            if column not in fields:
                db.execute(f"ALTER TABLE orders ADD COLUMN {column} {kind}")


client = cache(configured_client)


def save_day(shop, name, day, rows, historical):
    records = ((shop, name, row["id"], day.isoformat(), row["paid"], row["status"], row["refund_status"])
               for row in rows)
    with sqlite3.connect(DATABASE) as db:
        db.executemany("INSERT INTO orders(shop,name,order_id,day,paid,status,refund_status) VALUES(?,?,?,?,?,?,?) "
                       "ON CONFLICT(shop,order_id) DO UPDATE SET name=excluded.name,day=excluded.day,"
                       "paid=excluded.paid,status=excluded.status,refund_status=excluded.refund_status", records)
        if historical:
            db.execute("UPDATE progress SET next_day=max(next_day,?) WHERE shop=?",
                       ((day + timedelta(days=1)).isoformat(), shop))
        else:
            db.execute("UPDATE progress SET live_read=? WHERE shop=?",
                       (datetime.now(CHINA).isoformat(timespec="seconds"), shop))


def sync_shop(shop, name, today):
    now = datetime.now(CHINA).isoformat(timespec="seconds")
    yesterday = today - timedelta(days=1)
    with sqlite3.connect(DATABASE) as db:
        old = db.execute("SELECT ok FROM sync WHERE shop=?", (shop,)).fetchone()
        first = min(yesterday, date.fromisoformat(old[0][:10])) if old and old[0] else yesterday
        db.execute("INSERT INTO progress(shop,name,next_day,attempted) VALUES(?,?,?,?) "
                   "ON CONFLICT(shop) DO UPDATE SET name=excluded.name,attempted=excluded.attempted",
                   (shop, name, first.isoformat(), now))
        cursor = date.fromisoformat(db.execute("SELECT next_day FROM progress WHERE shop=?", (shop,)).fetchone()[0])
    reader = client()
    save_day(shop, name, today, reader.read_day(shop, today), False)
    # Recheck yesterday even after closing it, to pick up late status updates.
    if cursor != yesterday:
        save_day(shop, name, yesterday, reader.read_day(shop, yesterday), False)
    # Bound each historical batch so a long outage doesn't starve other stores.
    for _ in range(5):
        if cursor > yesterday:
            break
        save_day(shop, name, cursor, reader.read_day(shop, cursor), True)
        cursor += timedelta(days=1)
    with sqlite3.connect(DATABASE) as db:
        db.execute("INSERT OR REPLACE INTO sync VALUES(?,?,NULL)", (shop, now))


def poll(shops):
    timer = threading.Event()
    while True:
        for shop, name in shops.items():
            try:
                sync_shop(shop, name, datetime.now(CHINA).date())
            except (OSError, ValueError, sqlite3.Error) as exc:
                reason = str(exc) if isinstance(exc, SyncError) else "同步失败，下轮自动重试，请核对网络和服务配置"
                with sqlite3.connect(DATABASE) as db:
                    db.execute("INSERT INTO sync(shop,error) VALUES(?,?) ON CONFLICT(shop) "
                               "DO UPDATE SET error=excluded.error", (shop, reason))
        timer.wait(300)


def snapshot():
    with sqlite3.connect(DATABASE) as db:
        orders = [dict(platform="淘宝闪购", store=name, id=oid, date=day, paid=paid,
                       status=status, refundStatus=refund_status)
                  for name, oid, day, paid, status, refund_status in db.execute(
                      "SELECT name,order_id,day,paid,status,refund_status FROM orders ORDER BY day DESC")]
        attempts = db.execute("SELECT ok,error FROM sync").fetchall()
        shops = [dict(platform="淘宝闪购", shop=shop, store=name, attempted=attempted,
                      synced=live_read, error=error, pendingSince=next_day if next_day < datetime.now(CHINA).date().isoformat() else None)
                 for shop, name, attempted, live_read, next_day, error in db.execute(
                     "SELECT p.shop,p.name,p.attempted,p.live_read,p.next_day,s.error "
                     "FROM progress p LEFT JOIN sync s ON s.shop=p.shop ORDER BY p.name,p.shop")]
    times = [ok for ok, _ in attempts if ok]
    sources = [dict(platform="淘宝闪购", synced=max(times))] if times else []
    return dict(orders=orders, sources=sources, shops=shops, error=any(error for _, error in attempts))


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, data, mime):
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if status == 401:
            self.send_header("WWW-Authenticate", 'Basic realm="Hedian"')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        route = urlsplit(self.path).path
        if self.server.password:
            expected = b"Basic " + base64.b64encode(("owner:" + self.server.password).encode())
            received = self.headers.get("Authorization", "").encode()
            if not hmac.compare_digest(expected, received):
                return self.respond(401, b"Authentication required", "text/plain")
        if route == "/api/dashboard":
            return self.respond(200, json.dumps(snapshot()).encode(), "application/json")
        if route in WEB:
            filename, mime = WEB[route]
            return self.respond(200, (ROOT / filename).read_bytes(), mime)
        self.respond(404, b"Not found", "text/plain")


if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    password = os.environ.get("DASHBOARD_PASSWORD", "")
    shops = json.loads(os.environ.get("ELEME_SHOPS", "{}"))
    if (host != "127.0.0.1" or shops) and not password:
        raise SystemExit("Set DASHBOARD_PASSWORD in the hosting secret settings.")
    if not isinstance(shops, dict) or not all(s.isdigit() and isinstance(n,str) and n.strip() for s,n in shops.items()):
        raise SystemExit("ELEME_SHOPS must map numeric shop IDs to store names.")
    if shops and not all(os.environ.get(k) for k in ("ELEME_KEY","ELEME_SECRET")):
        raise SystemExit("Configure approved application credentials before enabling sync.")
    initialize()
    server = ThreadingHTTPServer((host, int(os.environ.get("PORT", "8080"))), Handler)
    server.password = password
    if shops:
        threading.Thread(target=poll, args=(shops,), daemon=True).start()
    server.serve_forever()
