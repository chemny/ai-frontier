"""Local episode dashboard for AI 最前沿."""
import argparse
import imports
import json
import re
import threading
import uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, urlencode, parse_qs
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
LOCK = threading.Lock()
STATIC = {"/": ("index.html", "text/html"), "/studio": ("index.html", "text/html"),
          "/studio.js": ("studio.js", "text/javascript")}


def video_title(source):
    parsed = urlsplit(source)
    host = parsed.hostname or ""
    if parsed.scheme not in ("http", "https"):
        return ""
    if host == "youtu.be" or host == "youtube.com" or host.endswith(".youtube.com"):
        video_id = parse_qs(parsed.query).get("v", [""])[0] or parsed.path.rstrip("/").split("/")[-1]
        if not re.fullmatch(r"[a-zA-Z0-9_-]{11}", video_id):
            return ""
        source = "https://youtu.be/" + video_id
        endpoint = "https://www.youtube.com/oembed"
    elif host in ("vimeo.com", "www.vimeo.com", "player.vimeo.com"):
        endpoint = "https://vimeo.com/api/oembed.json"
    elif host in ("www.tiktok.com", "tiktok.com"):
        endpoint = "https://www.tiktok.com/oembed"
    else:
        return ""
    query = urlencode({"url": source, "format": "json"})
    with urlopen(endpoint + "?" + query, timeout=5) as response:
        title = json.loads(response.read(262144)).get("title")
    return title.strip()[:100] if isinstance(title, str) else ""


class Dashboard(BaseHTTPRequestHandler):
    def reply(self, status, body, kind="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", kind + ("; charset=utf-8" if not kind.startswith("image/") else ""))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, status, payload):
        self.reply(status, json.dumps(payload, ensure_ascii=False).encode())

    def allowed_host(self):
        return self.headers.get("Host") in {f"127.0.0.1:{self.server.server_port}",
                                            f"localhost:{self.server.server_port}"}

    def drafts(self):
        return json.loads(self.server.state.read_text()) if self.server.state.exists() else []

    def project_asset(self, path, post=False):
        match = re.fullmatch(r'/api/import/([a-f0-9]{32})(?:/([a-z0-9.]+))?',path)
        if not match:
            return False
        key, name = match.groups()
        project = next((p for p in self.drafts() if p['id']==key),None)
        if not project:
            self.send_error(404)
            return True
        folder=self.server.state.parent/'imports'/key
        info=imports.status(folder)
        if post:
            if name=='upload' and not info.get('video'):
                folder.mkdir(parents=True,exist_ok=True)
                size=int(self.headers.get('Content-Length','0'))
                if size<=0:
                    self.send_error(400)
                    return True
                with imports.lock:
                    if folder in imports.active or imports.status(folder).get('video'):
                        self.send_error(409)
                        return True
                    with (folder/'incoming').open('wb') as target:
                        while size:
                            chunk=self.rfile.read(min(size,1024*1024))
                            if not chunk:
                                self.send_error(400)
                                return True
                            target.write(chunk)
                            size-=len(chunk)
                    previous=folder/'upload'
                    if previous.exists():
                        previous.rename(folder/('previous-'+uuid.uuid4().hex))
                    (folder/'incoming').replace(previous)
            elif name or (not project['source'] and not (folder/'upload').exists()):
                self.send_error(400)
                return True
            imports.start(folder,project)
            self.send_json(202,imports.status(folder))
        elif not name:
            self.send_json(200,info)
        elif info.get({'source.mp4':'video','source.jpg':'cover','transcript.txt':'lines'}.get(name)) and (folder/name).is_file():
            self.stream(folder/name,imports.types[name])
        else:
            self.send_error(404)
        return True

    def do_GET(self):
        if not self.allowed_host():
            self.send_error(403)
            return
        path = urlsplit(self.path).path
        if self.project_asset(path):
            return
        if path in STATIC:
            name, kind = STATIC[path]
            self.reply(200, (HERE / name).read_bytes(), kind)
        elif path == "/api/projects":
            self.send_json(200, {"drafts": self.drafts()})
        else:
            self.send_error(404)

    def stream(self, file, mime="video/mp4"):
        size = file.stat().st_size
        start, end = 0, size - 1
        range_header = self.headers.get("Range")
        if range_header:
            match = re.fullmatch(r"bytes=(\d{0,20})-(\d{0,20})", range_header)
            if match and any(match.groups()):
                left, right = match.groups()
                if left:
                    start = int(left)
                    end = min(end, int(right)) if right else end
                else:
                    start = max(0, size - int(right))
            if not match or not any(match.groups()) or start > end:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
        self.send_response(206 if range_header else 200)
        self.send_header("Content-Type", mime)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if range_header:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        with file.open("rb") as media:
            media.seek(start)
            left = end - start + 1
            try:
                while left and (chunk := media.read(min(left, 128 * 1024))):
                    self.wfile.write(chunk)
                    left -= len(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def do_POST(self):
        origin = self.headers.get("Origin")
        if not self.allowed_host() or origin != f"http://{self.headers.get('Host')}":
            self.send_error(403)
            return
        if self.project_asset(self.path,post=True):
            return
        if self.path == "/api/title":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 8192:
                    raise ValueError()
                title = video_title(json.loads(self.rfile.read(length))["source"])
            except (OSError, ValueError, TypeError, AttributeError, KeyError):
                title = ""
            self.send_json(200, {"title": title})
            return
        if self.path != "/api/projects":
            self.send_error(404)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 8192:
                raise ValueError()
            data = json.loads(self.rfile.read(size))
            title, source = data["title"].strip(), data["source"].strip()
            if not 0 < len(title) <= 100 or len(source) > 2000:
                raise ValueError()
            if source and (urlsplit(source).scheme not in {"https", "http"} or not urlsplit(source).hostname):
                raise ValueError()
        except (ValueError, KeyError, TypeError, AttributeError):
            self.send_json(400, {"error": "请填写选题名称，来源链接须以 http 或 https 开头。"})
            return
        draft = {"id": uuid.uuid4().hex, "title": title, "source": source,
                 "stage": "待整理素材", "created": datetime.now().isoformat(timespec="seconds")}
        with LOCK:
            drafts = self.drafts()
            drafts.insert(0, draft)
            imports.atomic_json(self.server.state, drafts)
        if source and data.get('importSource') is True:
            imports.start(self.server.state.parent/'imports'/draft['id'],draft)
        self.send_json(201, draft)



if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8812)
    parser.add_argument("--data", type=Path, default=Path.home()/".local/share/ai-frontier/studio")
    options = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", options.port), Dashboard) as server:
        server.state = options.data.resolve()/"studio-projects.json"
        print(f"http://127.0.0.1:{server.server_port}/studio", flush=True)
        server.serve_forever()
