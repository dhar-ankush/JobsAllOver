import argparse
import json
import threading
import webbrowser
from .storage import connect, home


def main():
    parser = argparse.ArgumentParser(description="JobPilot AI · local job application workspace")
    parser.add_argument("command", nargs="?", choices=["serve","sync","daily","prepare","demo","gmail"], default="serve")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    with connect("live"):
        pass
    if args.command in ("prepare","daily","demo"):
        from .queue import prepare,daily
        from .workflow import run
        try:
            result={"demo":lambda:run("demo"),"daily":daily,"prepare":prepare}[args.command]()
        except ValueError as exc:
            print(str(exc))
            return 1
        print(json.dumps(result, indent=2))
        return int(bool(result["errors"]))
    if args.command=="sync":
        from .sources import sync
        report = sync()
        print(json.dumps(report, indent=2))
        return int(bool(report["errors"]))
    if args.command=="gmail":
        from .sources import gmail_service
        if not (home()/"credentials.json").is_file():
            parser.error("Add Desktop OAuth credentials.json in the private directory first.")
        gmail_service(allow_login=True)
        print("Gmail connected. Enable Gmail in Sources to include it in sync.")
        return 0
    import uvicorn
    from .app import app
    from socket import socket
    with socket() as sock:
        sock.bind(("127.0.0.1", args.port))
        sock.listen(64)
        address = f"http://127.0.0.1:{sock.getsockname()[1]}/"
        print("JobPilot AI running at " + address + "  |  Ctrl+C to stop.", flush=True)
        if not args.no_browser:
            threading.Timer(1, webbrowser.open, args=(address,)).start()
        server = uvicorn.Server(uvicorn.Config(app, access_log=False, proxy_headers=False, log_level="warning"))
        server.run(sockets=[sock])
    return 0


if __name__=="__main__":
    raise SystemExit(main())
