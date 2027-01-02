import json
import os
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

HOST, PORT = "127.0.0.1", 8000
os.makedirs("docs", exist_ok=True)


class Receiver(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length).decode("utf-8")
        try:
            alert = json.loads(body)
        except json.JSONDecodeError:
            alert = {"raw": body}
        print("=" * 70)
        print(datetime.now().strftime("%H:%M:%S"), "ALERT RECEIVED")
        print(alert.get("text", body))
        for res in alert.get("top_resources", [])[:3]:
            print("   resource", res["resource_id"], "cost", res["cost"])
        with open("docs/alerts_received.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(alert) + "\n")
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        pass


print(f"Webhook receiver listening on http://{HOST}:{PORT}/alert  (press Ctrl+C to stop)")
HTTPServer((HOST, PORT), Receiver).serve_forever()