"""Serve the local APE agent over HTTP."""

import argparse
import json
from uuid import uuid4
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from agent import answer_text

import base64


CARD = {
    "protocolVersion": "0.3.0",
    "name": "ASEF practice agent",
    "description": "Local APE agent in development",
    "version": "0.1.0",

    "preferredTransport": "JSONRPC",
    "capabilities": {"streaming": False},
    
    "defaultInputModes": [
        "text/plain",
        "image/png",
        "image/jpeg",
    ],
    "defaultOutputModes": ["text/plain"],
    "skills": [],
    
}


class Receiver(BaseHTTPRequestHandler):
    def reply(self, status, payload=None):
        body = json.dumps(payload).encode() if payload is not None else b""
        self.send_response(status)
        self.send_header("Access-Control-Allow-Origin", "https://ape.llm.phd")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.reply(204)

    def do_GET(self):
        if self.path == "/.well-known/agent-card.json":
            self.reply(200, {**CARD, "url": f"http://127.0.0.1:{self.server.server_port}/"})
        else:
            self.reply(404)


    #image support  
    @staticmethod
    def parse_parts(parts):
        """Extract text and images from A2A message parts."""

        texts = []
        images = []

        for part in parts:
            if part["kind"] == "text":
                texts.append(part["text"])

            elif part["kind"] == "file":
                file = part["file"]

                if not file.get("mimeType", "").startswith("image/"):
                    raise ValueError("Unsupported file type.")

                image = file["bytes"]
                base64.b64decode(image, validate=True)

                images.append({"mime_type": file["mimeType"], "data": image}) #images.append(image)

        return "\n".join(texts), images        


    def do_POST(self):
        if self.headers.get("Origin") not in (None, "https://ape.llm.phd"):
            self.reply(403)
            return
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 10 * 1024 * 1024: #65536:
                self.reply(413)
                return
            request = json.loads(self.rfile.read(size))
            if not isinstance(request, dict):
                raise ValueError("Expected an object")
        except (ValueError, UnicodeError):
            self.reply(400)
            return

        envelope = {"jsonrpc": "2.0", "id": request.get("id")}
        if request.get("method") != "message/send":
            self.reply(200, {**envelope, "error": {"code": -32601, "message": "Unknown method"}})
            return
        try:
            # parts = request["params"]["message"]["parts"]
            # prompt = " ".join(part["text"] for part in parts if part.get("kind") == "text")
            # answer = answer_text(prompt)

            parts = request["params"]["message"]["parts"]

            prompt, images = self.parse_parts(parts)

            answer = answer_text(prompt, images=images)

            print("Final answer:", repr(answer))

        except RuntimeError as error:
            self.reply(200, {**envelope, "error": {"code": -32000, "message": str(error)}})
            return
        except (KeyError, AttributeError, TypeError, ValueError) as error:
            self.reply(200, {**envelope, "error": {"code": -32602, "message": str(error)}})
            return

        # message = {
        #     "kind": "message",
        #     "messageId": str(uuid4()),
        #     "role": "agent",
        #     "parts": [{"kind": "text", "text": answer}],
        # }
        # self.reply(200, {**envelope, "result": message})
        
        context_id = request["params"]["message"].get("contextId") or str(uuid4())

        message = {
            "kind": "message",
            "messageId": str(uuid4()),
            "role": "agent",
            "parts": [{"kind": "text", "text": answer}],
        }

        task = {
            "kind": "task",
            "id": str(uuid4()),
            "contextId": context_id,
            "status": {"state": "completed"},
            "history": [message],
        }

        self.reply(200, {**envelope, "result": task})

    


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=3000)
    args = parser.parse_args()
    with ThreadingHTTPServer(('127.0.0.1', args.port), Receiver) as server:
        print(f"APE receiver listening at http://127.0.0.1:{server.server_port}/", flush=True)
        server.serve_forever()

