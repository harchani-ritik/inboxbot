"""A small JSON API plus the built React UI, using only the standard library.

    GET  /api/state              results, reviews and engine info
    POST /api/run                re-run triage (after a policy change)
    GET  /api/policies           rules, teams and actions
    PUT  /api/policies           replace the rules (validated before saving)
    POST /api/reviews/<email>    approve or reject a draft
"""

from __future__ import annotations

import json
import mimetypes
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .config import ROOT, Settings
from .pipeline import run
from .policies import ACTIONS, TEAMS, PolicyError, load_policies, save_policies
from .storage import load_results, load_reviews, save_results, save_review

WEB_DIST = ROOT / "web" / "dist"
MAX_BODY_BYTES = 256 * 1024


class InboxApp:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._lock = threading.Lock()

    def triage(self) -> dict:
        with self._lock:
            results = run(self.settings)
            save_results(results, self.settings.output_dir)
            return results

    def state(self) -> dict:
        results = load_results(self.settings.output_dir) or self.triage()
        return {
            "results": results,
            "reviews": load_reviews(self.settings.output_dir),
            "config": {
                "use_model": self.settings.use_model,
                "model_enabled": self.settings.model_enabled,
                "model": self.settings.model.name,
            },
        }

    def policies(self) -> dict:
        return {"policies": [p.to_dict() for p in load_policies()], "teams": TEAMS, "actions": ACTIONS}


def make_handler(app: InboxApp) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path == "/api/state":
                self._json(app.state())
            elif self.path == "/api/policies":
                self._json(app.policies())
            else:
                self._static()

        def do_POST(self) -> None:
            if self.path == "/api/run":
                app.triage()
                self._json(app.state())
            elif self.path.startswith("/api/reviews/"):
                email_id = self.path.rsplit("/", 1)[-1]
                body = self._body()
                try:
                    reviews = save_review(app.settings.output_dir, email_id, body.get("status"), body.get("reply"))
                except ValueError as error:
                    self._json({"error": str(error)}, HTTPStatus.BAD_REQUEST)
                    return
                self._json({"reviews": reviews})
            else:
                self._json({"error": "Not found"}, HTTPStatus.NOT_FOUND)

        def do_PUT(self) -> None:
            if self.path != "/api/policies":
                self._json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
                return
            try:
                save_policies(self._body())
            except PolicyError as error:
                self._json({"error": str(error)}, HTTPStatus.BAD_REQUEST)
                return
            self._json(app.policies())

        def _body(self):
            length = min(int(self.headers.get("Content-Length", 0)), MAX_BODY_BYTES)
            try:
                return json.loads(self.rfile.read(length) or b"{}")
            except json.JSONDecodeError:
                return {}

        def _json(self, payload, status: HTTPStatus = HTTPStatus.OK) -> None:
            data = json.dumps(payload, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _static(self) -> None:
            if not WEB_DIST.exists():
                message = b"UI not built. Run: make ui   (or: cd web && npm install && npm run build)"
                self.send_response(HTTPStatus.NOT_FOUND)
                self.send_header("Content-Type", "text/plain")
                self.end_headers()
                self.wfile.write(message)
                return
            path = _safe_path(self.path.split("?", 1)[0])
            if path is None or not path.is_file():
                path = WEB_DIST / "index.html"  # single-page app fallback
            data = path.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", mimetypes.guess_type(path.name)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, format: str, *args) -> None:  # keep the terminal quiet
            pass

    return Handler


def _safe_path(url_path: str) -> Path | None:
    """Resolve a URL path inside web/dist, refusing anything that escapes it."""
    candidate = (WEB_DIST / url_path.lstrip("/")).resolve()
    return candidate if candidate.is_relative_to(WEB_DIST.resolve()) else None


def serve(settings: Settings) -> None:
    app = InboxApp(settings)
    print("Triaging the inbox...")
    results = app.triage()
    summary = results["summary"]
    print(f"{summary['total']} emails: {summary['drafted']} drafts, {summary['routed']} routed, {summary['ignored']} ignored.")

    server = ThreadingHTTPServer((settings.host, settings.port), make_handler(app))
    print(f"Inboxbot UI running at http://{settings.host}:{settings.port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
