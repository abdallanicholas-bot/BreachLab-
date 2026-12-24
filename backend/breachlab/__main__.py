import argparse
from getpass import getpass
from . import vault
import os
import secrets
from pathlib import Path

import uvicorn

from .accounts import provision
from .app import create_app
from .storage import database, initialize


def main():
    parser = argparse.ArgumentParser(description="Run a single local BreachLab workspace")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--dev", action="store_true", help="Print the Vite development URL")
    options = parser.add_mutually_exclusive_group()
    for command in ("analyst", "reviewer", "revoke"):
        options.add_argument("--" + command, metavar="NAME", help=command + " local account")
    options.add_argument("--accounts", action="store_true", help="List local accounts")
    options.add_argument("--backup", type=Path, metavar="FILE")
    options.add_argument("--restore", type=Path, metavar="FILE")
    options.add_argument("--protect", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Choose a port between 1 and 65535.")
    if args.dev and args.port != 8000:
        parser.error("The development proxy expects port 8000.")

    key = secrets.token_urlsafe(32)
    home = Path(os.environ.get("BREACHLAB_HOME", "~/.breachlab")).expanduser().resolve()
    path = home / "workspace.sqlite3"
    try:
        if args.restore:
            vault.restore(args.restore, path, getpass("Backup passphrase: "))
            print("Restored to", home)
            return
        if args.backup or args.protect:
            password = getpass("New passphrase (at least 12 characters): ")
            if password != getpass("Confirm passphrase: "):
                parser.error("Passphrases differ.")
            if args.backup:
                vault.backup(path, args.backup, password)
            else:
                if path.exists():
                    backup = home / ("before-protection-" + secrets.token_hex(6) + ".age")
                    vault.backup(path, backup, password)
                    print("Encrypted backup saved to", backup)
                initialize(path)
                vault.enable(path, password)
            print("Finished.")
            return
        initialize(path)
        if vault.locked(path):
            vault.unlock(path, getpass("Evidence passphrase: "))
        app = create_app(path, key)
    except (OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))
    if args.accounts:
        with database(app.state.database) as db:
            for row in db.execute("SELECT name,role,created_at FROM accounts ORDER BY name"):
                print(*row)
        return
    for role in ("analyst", "reviewer", "revoke"):
        name = getattr(args, role)
        if name:
            try:
                issued = provision(app.state.database, name, role)
            except ValueError as exc:
                parser.error(str(exc))
            print("Account key (shown once)\n" + issued if issued else "Access revoked.")
            return
    if not args.dev and not (app.state.dist / "index.html").is_file():
        parser.error("Build the frontend with npm run build or start in --dev mode.")
    port = 5173 if args.dev else args.port
    print(f"Open privately on this computer\nhttp://127.0.0.1:{port}/#key={key}", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, proxy_headers=False, access_log=False)


if __name__ == "__main__":
    main()
