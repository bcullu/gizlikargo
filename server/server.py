"""Kurye QR test sunucusu: cihazdan gelen okuma kayitlarini alir ve listeler.

Yalnizca Python standart kutuphanesini kullanir. Deneme icindir; gercek kullanimda
HTTPS ve duzgun bir kimlik dogrulama gerekir.

  python server/server.py                 (parolayi keys/device_token.txt dosyasindan okur)
  python server/server.py --port 8080 --token PAROLA

Tarayicida:  http://<bilgisayarin-ip-adresi>:8080/
"""
import argparse
import html
import hmac
import json
import sqlite3
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_FILE = Path(__file__).resolve().parent / "scans.db"   # --db ile degistirilebilir
STATUS_TEXT = {1: "İlk okuma", 2: "Tekrar okuma"}
MAX_BODY = 64 * 1024


def db():
    conn = sqlite3.connect(DB_FILE)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS scans (
               device TEXT NOT NULL,
               ts INTEGER NOT NULL,
               parcel_id TEXT NOT NULL,
               status INTEGER NOT NULL,
               received_at INTEGER NOT NULL,
               UNIQUE(device, ts, parcel_id, status)
           )"""
    )
    return conn


class Handler(BaseHTTPRequestHandler):
    token = ""

    def _send(self, code, body, content_type="application/json; charset=utf-8"):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path != "/api/scans":
            return self._send(404, '{"error":"not found"}')
        given = self.headers.get("X-Device-Token", "")
        if not hmac.compare_digest(given.encode(), self.token.encode()):
            return self._send(401, '{"error":"unauthorized"}')
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > MAX_BODY:
            return self._send(400, '{"error":"bad length"}')
        try:
            payload = json.loads(self.rfile.read(length))
            device = str(payload["device"])[:40]
            rows = [
                (device, int(s["ts"]), str(s["id"])[:40], int(s["status"]), int(time.time()))
                for s in payload["scans"]
            ]
        except (ValueError, KeyError, TypeError):
            return self._send(400, '{"error":"bad json"}')
        with db() as conn:
            # Cihaz yaniti alamayip ayni kayitlari yeniden gonderirse cift kayit olusmaz.
            cur = conn.executemany("INSERT OR IGNORE INTO scans VALUES (?,?,?,?,?)", rows)
            stored = cur.rowcount
        print(f"{device}: {len(rows)} kayit geldi, {stored} yeni")
        self._send(200, json.dumps({"received": len(rows), "stored": stored}))

    def do_GET(self):
        with db() as conn:
            rows = conn.execute(
                "SELECT device, ts, parcel_id, status, received_at FROM scans "
                "ORDER BY received_at DESC, ts DESC LIMIT 500"
            ).fetchall()
        if self.path == "/api/scans":
            keys = ["device", "ts", "id", "status", "received_at"]
            return self._send(200, json.dumps([dict(zip(keys, r)) for r in rows]))
        if self.path != "/":
            return self._send(404, '{"error":"not found"}')

        def fmt(ts):
            return time.strftime("%d.%m.%Y %H:%M:%S", time.localtime(ts)) if ts else "saat yok"

        body = "".join(
            f"<tr><td>{html.escape(d)}</td><td>{fmt(ts)}</td><td>{html.escape(pid)}</td>"
            f"<td>{STATUS_TEXT.get(st, st)}</td><td>{fmt(rec)}</td></tr>"
            for d, ts, pid, st, rec in rows
        )
        page = (
            "<!doctype html><html lang='tr'><meta charset='utf-8'>"
            "<meta http-equiv='refresh' content='5'><title>Kurye QR kayıtları</title>"
            "<style>body{font-family:sans-serif;margin:2rem}table{border-collapse:collapse}"
            "td,th{border:1px solid #ccc;padding:.4rem .8rem;text-align:left}</style>"
            f"<h1>Kurye QR kayıtları</h1><p>{len(rows)} kayıt. Sayfa 5 saniyede bir yenilenir.</p>"
            "<table><tr><th>Cihaz</th><th>Okuma zamanı</th><th>Kargo</th><th>Durum</th>"
            f"<th>Sunucuya ulaşma</th></tr>{body}</table></html>"
        )
        self._send(200, page, "text/html; charset=utf-8")

    def log_message(self, fmt, *args):
        pass


def main():
    ap = argparse.ArgumentParser(description="Kurye QR test sunucusu")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--token", help="cihaz parolasi (verilmezse keys/device_token.txt)")
    ap.add_argument("--db", help="veritabani dosyasi (verilmezse server/scans.db)")
    args = ap.parse_args()

    if args.db:
        global DB_FILE
        DB_FILE = Path(args.db)

    token = args.token
    if not token:
        token_file = ROOT / "keys" / "device_token.txt"
        if not token_file.exists():
            raise SystemExit("Parola yok. Once: python tools/keygen.py  (ya da --token verin)")
        token = token_file.read_text().strip()
    Handler.token = token

    print(f"Dinleniyor: http://0.0.0.0:{args.port}/   (durdurmak icin Ctrl+C)")
    ThreadingHTTPServer(("0.0.0.0", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
