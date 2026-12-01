import subprocess
import sys
import webbrowser
from http.server import ThreadingHTTPServer
from pathlib import Path

from dashboard import DashboardHandler, init_database

folder = Path(__file__).resolve().parent

init_database()

with ThreadingHTTPServer(("127.0.0.1", 8000), DashboardHandler) as server:
    listener = subprocess.Popen(
        [sys.executable, "-X", "utf8", str(folder / "watch_gmail.py")],
        cwd=folder,
    )

    try:
        url = "http://127.0.0.1:8000/"
        print(f"Dashboard: {url}", flush=True)
        webbrowser.open(url)
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if listener.poll() is None:
            listener.terminate()
            listener.wait()