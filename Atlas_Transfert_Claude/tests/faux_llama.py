"""Faux llama-server pour les tests : mêmes adresses et mêmes réponses que le vrai, sans IA."""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ARGS = dict(zip(sys.argv[1::2], sys.argv[2::2]))
MODEL = ARGS["-m"]
if "casse" in MODEL:
    print("error loading model: unknown model architecture: 'futur'", flush=True)
    sys.exit(1)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.send_response(200 if self.headers.get("Authorization") == "Bearer " + os.environ["LLAMA_API_KEY"] else 401)
        self.end_headers()

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.headers.get("Authorization") != "Bearer " + os.environ["LLAMA_API_KEY"]:
            self.send_response(401)
            return self.end_headers()
        self.send_response(200)
        self.end_headers()
        send = lambda d: self.wfile.write(b"data: " + json.dumps(d).encode() + b"\n\n")
        delta = lambda **d: send({"choices": [{"delta": d, "finish_reason": None}]})
        reason = "stop"
        if "muet" not in MODEL:
            if (body.get("chat_template_kwargs") or {}).get("enable_thinking"):
                delta(reasoning_content="Je réfléchis.")
            if body.get("tools") and body["messages"][-1]["role"] == "user":
                delta(tool_calls=[{"index": 0, "function": {"name": "meteo", "arguments": "{\"ville\": "}}])
                delta(tool_calls=[{"index": 0, "function": {"arguments": "\"Lyon\"}"}}])
                reason = "tool_calls"
            elif body["messages"][-1]["content"] == "montre":
                delta(content=json.dumps(body))
            else:
                delta(content="Bon")
                delta(content="jour")
        send({"choices": [{"delta": {}, "finish_reason": reason}]})
        send({"choices": [], "timings": {"prompt_n": 5, "prompt_ms": 10, "predicted_n": 20, "predicted_ms": 500}})
        self.wfile.write(b"data: [DONE]\n\n")


ThreadingHTTPServer(("127.0.0.1", int(ARGS["--port"])), Handler).serve_forever()
