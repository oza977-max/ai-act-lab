"""A web server on this Mac that plays the provider, for the P5-C03 tests."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from lab.bakeoff import BAKEOFF_GOLD

KEY = "made-up-key-for-tests-0123456789"


def gold_rows():
    return [
        json.loads(line)
        for line in BAKEOFF_GOLD.read_text(encoding="utf-8").split("\n")
        if line.strip()
    ]


def finished(text, status="completed", usage=True):
    """A reply in the shape Google documents: a thought step, then the answer."""
    return 200, {
        "id": "v1_made_up",
        "status": status,
        "object": "interaction",
        "model": "gemini-3.8-flash",
        "steps": [
            {"type": "thought", "signature": "c2lnbmF0dXJl"},
            {"type": "model_output", "content": [{"type": "text", "text": text}]},
        ],
        **(
            {
                "usage": {
                    "total_tokens": 5300,
                    "total_input_tokens": 5000,
                    "total_output_tokens": 100,
                    "total_thought_tokens": 200,
                }
            }
            if usage
            else {}
        ),
    }


def answers_right(wrong=(), review=()):
    """Answers every case from the gold set, apart from the ids given."""
    rows = gold_rows()

    def reply(body, n):
        row = next(r for r in rows if r["description"].strip() in body["input"])
        record = dict(row["gold"])
        if row["id"] in wrong:
            record.update(
                tier="minimal" if record["tier"] != "minimal" else "prohibited",
                route=None, annex_iii_area=None, annex_iii_point=None,
                annex_i_legislation=None, review_reason=None,
            )  # fmt: skip
        elif row["id"] in review:
            record.update(
                tier="needs-human-review", review_reason="missing-fact",
                route=None, annex_iii_area=None, annex_iii_point=None,
                annex_i_legislation=None,
            )  # fmt: skip
        return finished(json.dumps(record))

    return reply


def everything_written(folder):
    return "".join(
        p.read_text(encoding="utf-8") for p in folder.rglob("*") if p.is_file()
    )


class Provider:
    """`reply(body, n)` gives (status, reply) for the n-th request; bytes are sent as they are."""

    def __init__(self):
        self.reply = lambda body, n: finished("{}")
        self.requests, self.headers, self.paths = [], [], []
        self.redirect = None
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(
                    self.rfile.read(int(self.headers["Content-Length"])).decode()
                )
                outer.requests.append(body)
                outer.headers.append({k.lower(): v for k, v in self.headers.items()})
                outer.paths.append(self.path)
                status, reply = outer.reply(body, len(outer.requests))
                data = reply if isinstance(reply, bytes) else json.dumps(reply).encode()
                self.send_response(status)
                if outer.redirect:
                    self.send_header("Location", outer.redirect)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                outer.paths.append("GET " + self.path)
                outer.headers.append({k.lower(): v for k, v in self.headers.items()})
                self.send_response(200)
                self.end_headers()

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1beta/interactions"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
