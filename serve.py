from flow import ROOT, DATA
import threading
import sys
import webbrowser
import socket
import urllib.request
import json
import time
from flow.api import app, store
import uvicorn

URL = "http://127.0.0.1:18970"


def main():
    with socket.socket() as s:
        try:
            s.bind(("127.0.0.1", 18970))
        except OSError:
            u = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            if (
                "CityFlow"
                in json.load(u.open(URL + "/openapi.json", timeout=4))["info"]["title"]
            ):
                if "--silent" not in sys.argv:
                    webbrowser.open(URL)
                return
            raise
    if not (ROOT / "web/dist/index.html").exists():
        raise RuntimeError("先构建前端")
    flag = DATA / "stop.server"
    flag.unlink(missing_ok=True)
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=18970, log_level="warning")
    )

    def watch():
        while not server.started and not server.should_exit:
            time.sleep(0.1)
        if "--silent" not in sys.argv:
            webbrowser.open(URL)
        while not server.should_exit:
            if flag.exists():
                flag.unlink(missing_ok=True)
                server.should_exit = True
            time.sleep(0.5)

    try:
        if "--readonly" not in sys.argv:
            store.start()
        print("CityFlow " + URL, flush=True)
        threading.Thread(target=watch, daemon=True).start()
        server.run()
    finally:
        store.stop()


if __name__ == "__main__":
    main()
