"""Local boot coordinator. The browser receives one short-lived startup ticket."""
import argparse
import sys
import json
import os
from pathlib import Path
import secrets
import socket
import sqlite3
import threading
import time
import webbrowser

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field, SecretStr
import uvicorn

from . import vault, updates
from .app import create_app
from .boundary import LocalBoundary
from .storage import MIGRATIONS, database, initialize
from .workspace import Input

VERSION = "0.3.0"
UI = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2])) / "frontend" / "dist"


class Options(Input):
    folder: str = Field(min_length=1,max_length=700)
    analyst: str = Field(pattern=r"^[a-zA-Z0-9_. -]{1,40}$")
    password: SecretStr
    external: bool
    restore: str = Field(default="",max_length=700)


class Password(Input):
    password: SecretStr


def local(value):
    if value.startswith(("\\\\","//")) or "\x00" in value:
        raise ValueError("Choose an absolute local path.")
    p=Path(value).expanduser()
    if not p.is_absolute():
        raise ValueError("Choose an absolute local path.")
    return p.resolve()


def upgrade_status(path):
    if not path.exists():
        return False, False
    with database(path) as db:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        protected = version>=11 and bool(vault.config(db))
    return version!=len(list(MIGRATIONS.glob("*.sql"))), protected


def new_app(key):
    app=FastAPI(openapi_url=None,docs_url=None,redoc_url=None)
    app.add_middleware(LocalBoundary,key=key,path=None)
    return app


class Desktop:
    def __init__(self, home, config, force=False):
        self.key=secrets.token_urlsafe(32)
        self.ticket=secrets.token_urlsafe(32)
        self.expires=time.monotonic()+120
        self.config=config
        self.current=None
        self.server=None
        self.lock=threading.Lock()
        self.boot=new_app(self.key)
        self.exchange=new_app(self.ticket)
        self.issue_routes()
        self.home=home
        self.name="Local analyst"
        self.external=False
        self.error=""
        self.upgrade=self.protected=False
        try:
            saved=config.is_file()
            if saved:
                opts=json.loads(config.read_text(encoding="utf-8"))
                self.home=local(opts["folder"])
                self.name=opts["analyst"]
                self.external=opts["external"]
            self.path=self.home/"workspace.sqlite3"
            self.upgrade,self.protected=upgrade_status(self.path)
            if saved and not force and not self.upgrade and not self.protected and self.path.exists():
                self.open_workspace("")
        except (ValueError,KeyError,RuntimeError,OSError,sqlite3.Error):
            self.path=self.home/"workspace.sqlite3"
            self.error="The saved location could not be opened. Check the folder and its permissions."

    def open_workspace(self,password):
        self.home.mkdir(mode=0o700,parents=True,exist_ok=True)
        if self.path.is_symlink():
            raise ValueError("Choose a private directory without a database symlink.")
        existing=self.path.exists()
        if existing:
            with database(self.path) as db:
                vault.validate_snapshot(db)
        initialize(self.path)
        if vault.locked(self.path):
            vault.unlock(self.path,password)
        elif password:
            with database(self.path) as db:
                protected=bool(vault.config(db))
            if not protected:
                if existing and self.path.stat().st_size:
                    vault.backup(self.path,self.home/("before-protection-"+secrets.token_hex(5)+".age"),password)
                vault.enable(self.path,password)
        app=create_app(self.path,self.key,operator_name=self.name)
        app.state.desktop=True
        app.state.external=self.external
        self.config.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        temp=self.config.with_name(".launch-"+secrets.token_hex(8))
        vault.private_file(temp,json.dumps(dict(folder=str(self.home),analyst=self.name,external=self.external)).encode())
        os.replace(temp,self.config)
        self.current=app

    def issue_routes(self):
        @self.exchange.post("/api/start")
        async def exchange():
            if not self.ticket or time.monotonic()>self.expires:
                raise HTTPException(401,"Launch ticket expired. Restart BreachLab.")
            self.ticket=None
            return {"key":self.key}

        @self.boot.get("/")
        def index():
            return FileResponse(UI/"index.html")

        self.boot.mount("/assets",StaticFiles(directory=UI/"assets"))

        @self.boot.get("/api/workspace")
        def setup():
            return {"setup":True,"folder":str(self.home),"analyst":self.name,"external":self.external,
                    "version":VERSION,"upgrade":self.upgrade,"protected":self.protected,"error":self.error}

        @self.boot.post("/api/desktop/prepare")
        def prepare(body:Options):
            with self.lock:
                if self.current:
                    raise HTTPException(409,"Workspace already running.")
                try:
                    self.home=local(body.folder)
                    self.path=self.home/"workspace.sqlite3"
                    self.external=body.external
                    self.name=body.analyst.strip()
                    password=body.password.get_secret_value()
                    if not self.name or (password and len(password)<12):
                        raise ValueError("Enter an analyst name and use 12 or more characters for a passphrase.")
                    if body.restore:
                        vault.restore(local(body.restore),self.path,password)
                        self.protected=upgrade_status(self.path)[1]
                        if self.protected:
                            return {"ready": False, "unlock": True}
                        password=""
                    self.open_workspace(password)
                    return {"ready":True}
                except (ValueError,OSError,sqlite3.Error,RuntimeError) as exc:
                    detail=str(exc) if isinstance(exc,ValueError) else "Check free space, folder permissions and database version."
                    raise HTTPException(422,detail[:260]) from None

        @self.boot.post("/api/desktop/backup")
        def backup(body:Password):
            with self.lock:
                target=self.home/("breachlab-"+secrets.token_hex(6)+".age")
                try:
                    vault.backup(self.path,target,body.password.get_secret_value())
                    return {"file":str(target)}
                except (OSError,ValueError,sqlite3.Error):
                    raise HTTPException(422,"Check workspace access and use a passphrase of at least 12 characters.") from None

        @self.boot.post("/api/desktop/version")
        def version():
            return updates.check(VERSION)

        @self.boot.post("/api/desktop/stop")
        async def stop():
            self.server.should_exit=True
            return {"stopping":True}

    async def __call__(self,scope,receive,send):
        path=scope.get("path","")
        app=self.exchange if path=="/api/start" else self.boot if path.startswith("/api/desktop/") else self.current or self.boot
        await app(scope,receive,send)


def main():
    parser=argparse.ArgumentParser(description="BreachLab "+VERSION)
    parser.add_argument("--port",type=int,default=0)
    parser.add_argument("--no-browser",action="store_true")
    parser.add_argument("--setup",action="store_true")
    args=parser.parse_args()
    if not 0<=args.port<=65535:
        parser.error("Choose a port from 1 to 65535 or zero for automatic selection.")
    home=Path(os.getenv("BREACHLAB_HOME","~/.breachlab")).expanduser().resolve()
    config=home/"launch.json" if os.getenv("BREACHLAB_HOME") else Path.home()/".breachlab-launch.json"
    print("BreachLab",VERSION,"- Checking the workspace...",flush=True)
    if not (UI/"index.html").is_file():
        parser.error("The interface is missing. Extract the entire application folder.")
    desktop=Desktop(home,config,args.setup)
    with socket.socket() as listener:
        try:
            listener.bind(("127.0.0.1",args.port))
        except OSError:
            parser.error("That port is busy. Close your other copy or choose a different port.")
        port=listener.getsockname()[1]
        url=f"http://127.0.0.1:{port}/#start={desktop.ticket}"
        server=uvicorn.Server(uvicorn.Config(desktop,host="127.0.0.1",port=port,proxy_headers=False,
                              access_log=False,log_level="critical",lifespan="off",ws="none"))
        desktop.server=server

        def launch():
            for _ in range(200):
                if server.started:
                    break
                time.sleep(.05)
            else:
                print("BreachLab could not start. Reopen the application.",flush=True)
                server.should_exit=True
                return
            print("BreachLab is running. Use Stop BreachLab before closing the browser.",flush=True)
            if args.no_browser:
                print(url,flush=True)
            else:
                print("Opening your browser...",flush=True)
                try:
                    opened = webbrowser.open(url, new=2)
                except (OSError, webbrowser.Error):
                    opened = False
                if not opened:
                    print("No default browser. Restart with --no-browser to display a private link.",flush=True)
                    server.should_exit=True

        threading.Thread(target=launch,daemon=True).start()
        try:
            server.run(sockets=[listener])
        except KeyboardInterrupt:
            pass
        print("BreachLab stopped.",flush=True)


if __name__=="__main__":
    main()
