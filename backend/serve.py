"""Cross-platform launcher: picks the first free local port and starts uvicorn.

`start.cmd` / `start.ps1` call this module so an old demo process holding port
8060 does not prevent the current build from starting. The chosen URL is printed
before uvicorn starts.
"""
from __future__ import annotations

import argparse
import os
import socket
from pathlib import Path

import uvicorn


def free_port(preferred: int, attempts: int = 20) -> int:
    for port in range(preferred, preferred + attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    raise SystemExit(f"No free port found in {preferred}-{preferred + attempts - 1}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8060)
    args = parser.parse_args()
    port = free_port(args.port)
    root = Path(__file__).resolve().parent.parent
    os.environ.setdefault("KANGNING_DB", str(root / "data" / "kangning.sqlite3"))
    if port != args.port:
        print(f"Port {args.port} is occupied; using {port} instead.")
    print(f"Kangning Shanzhi: http://127.0.0.1:{port}")
    print(f"Database: {os.environ['KANGNING_DB']}")
    print("Press Ctrl+C to stop.")
    uvicorn.run("backend.app:app", host="127.0.0.1", port=port, log_level="info")


if __name__ == "__main__":
    main()
