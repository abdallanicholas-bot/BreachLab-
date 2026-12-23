# BreachLab

A local-first cybersecurity workspace for investigating suspicious messages, organizing incident evidence and practicing defense in synthetic labs.

**Milestones 0–1** deliver a local workspace with a live dashboard, searchable investigations and persistent preferences. Create a case, record what you observed, change its status and reopen it after a restart. Unfinished tools are labeled in the interface. There is no live attack engine, VM host or external reputation service.

## Run locally

Use Python 3.12, Node.js 24 and npm. Run these commands from the repository root after cloning. The virtual environment only needs to be created once.

```sh
git clone https://github.com/abdallanicholas-bot/BreachLab-.git
cd BreachLab-
python -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
cd backend
python -m breachlab
```

On Windows PowerShell, use `.\.venv\Scripts\Activate.ps1` in place of `source .venv/bin/activate`. On systems where Python 3 is called `python3`, use that command to create the environment.

Open the **private local link** printed in the terminal. Keep it private because it contains the current launch key. If prompted to unlock, paste only the characters after `#key=`. A restart creates a new key. Press Ctrl+C to stop. To resume later, activate the environment and run `python -m breachlab` from `backend/`.

## Local data and scope

- The server listens on `127.0.0.1:8000`. Choose another local port with `--port 8010`.
- The default database is `~/.breachlab/workspace.sqlite3`. Set `BREACHLAB_HOME` to a private directory outside the checkout to isolate a workspace. Stop the server before backing up the directory.
- Use a trusted, single-user computer with protected storage. SQLite data is **unencrypted**. Locking clears this tab's key. Restart the server to invalidate all keys.
- After installing and building, runtime processing is local. Do not expose this development build to a network.

## Project guides

[Architecture and trust boundaries](ARCHITECTURE.md) · [Development and tests](DEVELOPMENT.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)
