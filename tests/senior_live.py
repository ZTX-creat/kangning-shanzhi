"""Run a browser against a loopback server with a temporary demo database."""
import os
import secrets
import sqlite3
import subprocess
import sys
import socket
import threading
import time
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import uvicorn
from sqlalchemy import select

def run():
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/'browser.sqlite3'
        with closing(sqlite3.connect(Path(sys.argv[1]).resolve().as_uri()+'?mode=ro',uri=True)) as src,closing(sqlite3.connect(path)) as dst:
            src.backup(dst)
        os.environ.update(KANGNING_DB=str(path),SHANZHI_DATABASE_URL='sqlite:///'+path.as_posix(),YISHAN_JWT_SECRET=secrets.token_hex(36))
        from backend.app import app
        from backend.accounts.db import SessionLocal,engine
        from backend.accounts.models import User
        from backend.accounts.security import hash_password
        with closing(socket.socket()) as sock:
            sock.bind(('127.0.0.1',0))
            server=uvicorn.Server(uvicorn.Config(app,log_level='warning'))
            thread=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
            thread.start()
            try:
                for _ in range(150):
                    if server.started:break
                    time.sleep(.1)
                assert server.started
                password=secrets.token_hex(16)
                with SessionLocal() as db:
                    db.scalar(select(User).filter_by(username='zhang')).password_hash=hash_password(password)
                    db.commit()
                subprocess.run([sys.argv[2],'tests/senior_live.mjs',str(sock.getsockname()[1])],
                               input=password,text=True,check=True,timeout=55)
            finally:
                server.should_exit=True
                thread.join(10)
                engine.dispose()

if __name__=='__main__':
    run()
