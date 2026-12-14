import email.utils
import http.client
import json
import random
import select
import socket
from pathlib import Path
from urllib.parse import urlsplit
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROUTES = Path.home() / "Library/Application Support/Code/User/llm-retry-routes.json"
SLOT = threading.Lock()
DELAYS = (5, 10, 20, 30)
mode = "play"
generation = 0


def normalize_reasoning(body):
    try:
        payload = json.loads(body)
    except (ValueError, UnicodeError):
        return body
    if not isinstance(payload, dict):
        return body
    messages = payload.get("messages")
    if not isinstance(messages, list):
        return body
    changed = False
    for message in messages:
        if not isinstance(message, dict) or message.get("role") != "assistant":
            continue
        if "reasoning" in message:
            alias = message.pop("reasoning")
            if not message.get("reasoning_content"):
                message["reasoning_content"] = alias
            changed = True
    return json.dumps(payload, ensure_ascii=True, separators=(",", ":")).encode() if changed else body


def retry_delay(attempt, retry_after):
    try:
        minimum = float(retry_after)
    except ValueError:
        try:
            minimum = email.utils.parsedate_to_datetime(retry_after).timestamp() - time.time()
        except (ValueError, TypeError, OverflowError):
            minimum = 0
    delay = DELAYS[min(attempt - 1, len(DELAYS) - 1)]
    return max(minimum, delay * random.uniform(0.9, 1.1))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/control":
            self.reply(200, json.dumps({"state": mode}).encode())
        else:
            self.reply(404, b'{"error":"Unknown route"}')

    def reply(self, status, body, content_type="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        global mode, generation
        if self.path == "/control":
            command = self.headers.get("X-LLM-Control")
            if self.headers.get("Origin") or command not in ("play", "pause", "stop"):
                self.reply(403, b'{"error":"Invalid control request"}')
                return
            mode = command
            if command == "stop":
                generation += 1
            self.reply(200, json.dumps({"state": mode}).encode())
            return
        parts = self.path.split("/")
        try:
            routes = json.loads(ROUTES.read_text())
            upstream = urlsplit(routes[parts[1]])
            hostname = upstream.hostname or ""
            valid_host = hostname == "nvidia.com" or hostname.endswith(".nvidia.com")
            if (parts[2:] != ["v1", "chat", "completions"] or upstream.scheme != "https"
                    or not valid_host or upstream.username or upstream.password
                    or upstream.query or upstream.fragment):
                raise ValueError("Invalid upstream route")
        except (OSError, ValueError, IndexError, KeyError):
            self.reply(404, b'{"error":"Unknown NVIDIA route"}')
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size <= 0:
                raise ValueError("Empty body")
            body = self.rfile.read(size)
        except ValueError:
            self.reply(400, b'{"error":"Invalid request"}')
            return

        deadline = time.monotonic() + 300
        if not SLOT.acquire(timeout=300):
            self.reply(422, b'{"error":{"message":"Local LLM queue timed out"}}')
            return
        try:
            if not self.client_closed():
                self.forward(normalize_reasoning(body), deadline, upstream)
        except (BrokenPipeError, ConnectionResetError):
            return
        finally:
            SLOT.release()

    def client_closed(self, wait=0):
        readable, _, _ = select.select([self.connection], [], [], wait)
        return bool(readable) and not self.connection.recv(1, socket.MSG_PEEK)

    def forward(self, body, deadline, destination):
        headers = {"Content-Type": "application/json"}
        if self.headers.get("Authorization"):
            headers["Authorization"] = self.headers["Authorization"]

        original_generation = generation
        for attempt in range(1, 16):
            if attempt > 1 and (generation != original_generation or mode == "stop"):
                break
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            upstream = http.client.HTTPSConnection(destination.hostname, destination.port, timeout=remaining)
            try:
                upstream.request("POST", destination.path or "/", body=body, headers=headers)
                response = upstream.getresponse()
                content_type = response.getheader("Content-Type", "application/json")
                if 200 <= response.status < 300:
                    self.send_response(response.status)
                    self.send_header("Content-Type", content_type)
                    self.end_headers()
                    try:
                        while chunk := response.read1(65536):
                            self.wfile.write(chunk)
                            self.wfile.flush()
                    except (OSError, http.client.HTTPException):
                        self.log_message("LLM stream disconnected")
                    return

                error = response.read()
                overload = response.status == 429 or response.status in (502, 503) and any(
                    marker in error.lower()
                    for marker in (b"overloaded", b"upstream_provider_rate_limit")
                )
                if not overload:
                    self.reply(response.status, error, content_type)
                    return
                if mode == "stop" or generation != original_generation:
                    self.reply(422, b'{"error":{"message":"NVIDIA NIM overloaded. Extended Retry is stopped."}}')
                    return
                delay = retry_delay(attempt, response.getheader("Retry-After", ""))
                self.log_message("NIM overloaded, attempt %d/15, next delay %.1fs", attempt, delay)
            except TimeoutError:
                break
            except (OSError, http.client.HTTPException):
                self.reply(422, b'{"error":{"message":"Local proxy could not connect to NVIDIA NIM"}}')
                return
            finally:
                upstream.close()
            if attempt == 15 or time.monotonic() + delay >= deadline:
                break
            next_attempt = time.monotonic() + delay
            while time.monotonic() < deadline:
                if generation != original_generation or mode == "stop":
                    break
                if mode == "play" and time.monotonic() >= next_attempt:
                    break
                if self.client_closed(0.25):
                    return

        self.reply(422, b'{"error":{"message":"NVIDIA NIM retry budget exhausted (15 attempts or 5 minutes).","code":"llm_retry_exhausted"}}')


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 18767), Handler).serve_forever()
