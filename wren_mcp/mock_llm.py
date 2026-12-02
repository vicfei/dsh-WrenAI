#!/usr/bin/env python3
"""Deterministic OpenAI-compatible mock for CI: any /chat/completions request
gets the anchors SQL back. Zero keys, zero nondeterminism — the full
wren_ask path (engine → curl → LLM → guarded SQL → duckdb → calibers riding)
runs end-to-end in CI against it."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

ANCHORS_SQL = ("SELECT (SELECT COUNT(*) FROM v_ops_citations WHERE cited_at >= TIMESTAMP '2026-11-01' AND cited_at < TIMESTAMP '2026-12-01') AS citation_count, "
               "(SELECT COUNT(DISTINCT session_id) FROM v_ops_citations WHERE cited_at >= TIMESTAMP '2026-11-01' AND cited_at < TIMESTAMP '2026-12-01') AS session_count, "
               "(SELECT COUNT(DISTINCT user_attr) FROM v_ops_citations WHERE cited_at >= TIMESTAMP '2026-11-01' AND cited_at < TIMESTAMP '2026-12-01') AS user_count, "
               "(SELECT COUNT(*) FROM v_ops_questions WHERE q_at >= TIMESTAMP '2026-11-01' AND q_at < TIMESTAMP '2026-12-01') AS question_count")

class H(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("content-length", 0)); self.rfile.read(n)
        inner = json.dumps({"sql": ANCHORS_SQL,
                       "metrics_used": ["kb_refs", "qa_sessions", "um_users", "kb_questions"]})
        body = json.dumps({"id": "mock", "object": "chat.completion", "model": "mock",
                           "choices": [{"index": 0, "message": {"role": "assistant", "content": inner},
                                        "finish_reason": "stop"}]}).encode()
        self.send_response(200); self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass

if __name__ == "__main__":
    import sys
    HTTPServer(("0.0.0.0", int(sys.argv[1] if len(sys.argv) > 1 else 9201)), H).serve_forever()
