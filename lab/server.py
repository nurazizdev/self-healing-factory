"""Controlled break target. Serves whatever lab/templates/_serving.html points at.

Real sites will not change their DOM on cue during a 4-minute demo video, so the
break/heal proof runs against a page we own. The hackathon brief explicitly says
"break something on purpose", and this is how you do that reproducibly on camera.
Real sources are still scraped for real; only the mutation demo uses this page.
"""
import http.server, socketserver, pathlib, shutil, sys

HERE = pathlib.Path(__file__).resolve().parent
TPL = HERE / "templates"
SERVING = TPL / "_serving.html"
PORT = 8099


def set_version(which: str):
    src = TPL / ("mutated.html" if which == "v2" else "current.html")
    shutil.copy(src, SERVING)
    print(f"lab page now serving {src.name}")


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.rstrip("/") in ("/lab", ""):
            if not SERVING.exists():
                set_version("v1")
            body = SERVING.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_error(404)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in ("v1", "v2"):
        set_version(sys.argv[1]); sys.exit(0)
    if not SERVING.exists():
        set_version("v1")
    # SO_REUSEADDR on Windows lets a second server silently double-bind the
    # port; localhost-only bind also avoids the firewall consent popup on camera
    socketserver.TCPServer.allow_reuse_address = (sys.platform != "win32")
    with socketserver.TCPServer(("127.0.0.1", PORT), H) as s:
        print(f"lab target on http://localhost:{PORT}/lab  (ctrl-c to stop)")
        s.serve_forever()
