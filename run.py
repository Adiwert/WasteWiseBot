"""
Start WasteWise:   python run.py

Options:
    python run.py --port 8000      (default 8000)
    python run.py --reload         restart automatically when you save a .py file (for development)
    python run.py --lan            let phones on the same Wi-Fi open the dashboard (booth)
    python run.py --no-browser     don't open the browser by itself
"""

import argparse
import os
import sys
import threading
import webbrowser
from pathlib import Path

import uvicorn

if __name__ == "__main__":
    # works from any folder: always start in the project folder
    os.chdir(Path(__file__).resolve().parent)
    sys.path.insert(0, os.getcwd())
    parser = argparse.ArgumentParser(description="Start the WasteWise app.")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--reload", action="store_true")
    parser.add_argument("--lan", action="store_true", help="listen on the local network, not just this laptop")
    parser.add_argument("--no-browser", action="store_true", help="don't open the browser")
    args = parser.parse_args()
    if not args.no_browser:
        # open the live demo in the normal browser (Chrome / Edge) once the app is up
        threading.Timer(2.0, webbrowser.open, [f"http://localhost:{args.port}/demo"]).start()
    # tell the app how it was started (the booth QR code needs the address phones can reach)
    os.environ["WASTEWISE_LAN"] = "1" if args.lan else "0"
    os.environ["WASTEWISE_PORT"] = str(args.port)
    uvicorn.run("app:app", host="0.0.0.0" if args.lan else "127.0.0.1", port=args.port, reload=args.reload)
