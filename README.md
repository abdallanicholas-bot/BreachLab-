# BreachLab

**Version 0.3.0 · Local-first browser application**

[Standalone setup](#start-the-standalone-app) · [Guided case](#guided-investigation) · [Release notes and verification](RELEASE.md)

BreachLab brings email analysis, digital forensics and defensive training into one workspace. Run a simulated incident, preserve the generated logs and email in a case, review the timeline and export a report. You can also import your own authorized evidence.

Use a trusted computer. The range models devices and policy decisions locally. It creates no real machines or traffic. External reputation checks are optional and require confirmation.

| Available now | What you can do |
| --- | --- |
| Dashboard | Start a guided case or review open cases, activity, indicator counts and indexed events. |
| Threat Intelligence | Review domains, URLs, IPs, hashes and public certificates. Search the shared indicator inventory and link observations to cases. |
| Phishing Analysis | Upload an `.eml` file or paste raw text. Review decoded headers, reported SPF, DKIM and DMARC, body text, defanged web links, attachment metadata and SHA-256 hashes. Check URL structure and file signatures, review optional reputation results and export JSON. |
| Investigations | Start a case from an email or link it to an existing case. Record notes, change status, filter and search. Reopen associated analyses without re-importing. |
| Forensics | Preserve sources, verify digests, record custody and reconstruct a timeline across files. |
| Cyber Range | Edit a virtual topology and replay defensive exercises using saved settings. |
| Reports | Combine findings, evidence, lab history and timelines in JSON, plain text or a printable PDF. |
| Settings | Choose local or UTC time, table density and whether to show recent activity. |

## Start the standalone app

1. Get the matching native archive from a successful [Native packages build](https://github.com/abdallanicholas-bot/BreachLab-/actions/workflows/native.yml) or the provided release package. Extract any outer ZIP, then extract the application archive. Keep the entire folder together.
2. Open **BreachLab.exe** on Windows or **BreachLab** on Linux or macOS. Python is bundled and Node.js is only needed for building from source. The browser opens automatically. Use builds you trust. These are unsigned development builds.
3. Choose **Start setup**, accept the default workspace or paste a private local folder, and enter your analyst name. Keep external lookups off for local training. If you encrypt originals, save your passphrase somewhere safe.
4. Choose **Open workspace**, then **Launch BreachLab**. On later starts, the app returns to the saved workspace. A protected workspace still asks for its passphrase.
5. Save changes and use **Stop BreachLab** in the sidebar before closing the tab. If you locked the tab, you can stop the server with Ctrl+C in the launcher window.

For an upgrade, [back up first](#backup-and-recovery). See [launcher and recovery](#standalone-launcher) for options. Native builds require a compatible OS and architecture. A GitHub source ZIP needs the developer tools below.

## Start from source

Install **Python 3.12** with pip and venv, and **Node.js 24** with npm. Extract the entire ZIP into a writable folder. Open a terminal in the folder containing `launch.py`. Git is optional.

**Windows** · Double-click **Start BreachLab.cmd** to check prerequisites and start setup, or use PowerShell.

```powershell
py -3.12 launch.py
```

**Linux or macOS**

```sh
python3.12 launch.py
```

The first run downloads dependencies, creates `.venv`, builds the interface and starts the server. The default browser opens automatically. Keep the launcher running while you work. Choose **Stop BreachLab** to exit. Run the same command to reopen your cases with a new link.

- Add `--setup-only` to prepare the installation without starting it, `--rebuild` to reinstall dependencies and rebuild, or `--port 8010` to request a fixed local port.
- If Python is named `python` or `python3`, check its version with `--version` and substitute that command. If npm is missing after setup, reopen the terminal.
- Upgrading an existing workspace? [Back it up first](#backup-and-recovery). The server applies database migrations at startup.

### First investigation

1. Open **Cyber Range**, save the starter lab and run **Containment**. Select **Investigate run** with **A new training case**.
2. In **Forensics**, expand `training.eml`, select **Verify SHA-256**, then open **Email analysis**. Compare the reported authentication result with the attachment and link details.
3. Return to the case in **Forensics → Timeline**. Select a process event to inspect relationships. The training events are indexed automatically.
4. Open **Case report**. Select **Edit narrative**, record observations and uncertainties, save, then choose an export. To repeat the exercise, go back to the saved lab, isolate the workstation and save it before running again.

## Manual installation

To use the manual server instead of the setup wizard, use Git, Python 3.12, Node.js 24 and npm. The following commands clone the project and build the interface. If you already have the repository open, start at the virtual environment step.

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

For manual installation on Windows PowerShell, use `.\.venv\Scripts\Activate.ps1` in place of `source .venv/bin/activate`. On systems where Python 3 is called `python3`, use that command to create the environment.

Open the **private local link** printed in the terminal. Keep it private because it contains the current launch key. If prompted to unlock, paste only the characters after `#key=`. A restart creates a new key. Press Ctrl+C to stop. To resume later, activate the environment and run `python -m breachlab` from `backend/`.

## Try a training message

1. Choose **Analyze email** on the dashboard, then **Load training email**. This fills the editor with a synthetic message using reserved addresses.
2. Select **Analyze email** to save it. Compare the From and Reply-To domains. Check the reported SPF failure, the two web references and the attachment hash.
3. Enter a case name and choose **Create and link**. Add notes, save and reopen the case from the dashboard. The linked email opens the original analysis.
4. Use **Export JSON** on the email review page for a portable copy. The export contains sensitive message text and metadata. Protect it like the source email.

## What the analysis means

- **Review** highlights observations worth checking. **Elevated** flags potentially active files or archive members. **No flags** only means the implemented rules did not match. These results cannot certify a message as safe.
- Authentication results are claims present in supplied headers. BreachLab does not independently verify mail authentication or fetch linked pages. Reputation checks are optional. Compare claims to trusted gateway logs.
- Use original files for byte-preserving imports. Pasting converts text to UTF-8 with browser line endings. Each submission creates a new local evidence record. Linking the same item to a case again is idempotent.
- Messages are limited to 2 MiB and 80 MIME parts. Nested messages and multipart attachments are rejected. The body preview and link search cover up to 128 KiB of decoded text. The interface reports extraction limits.
- HTML is reduced to text. The app does not open links, fetch remote images, run attachments or unpack archives. The parser uses a time-limited subprocess under the current OS user. It has no dedicated VM or OS sandbox. Use synthetic or authorized data on an appropriately isolated machine.

## Local data and scope

- BreachLab binds to `127.0.0.1`. The desktop and source launchers select an available port. The manual server defaults to port 8000. Use `--port 8010` to specify a port.
- The default database is `~/.breachlab/workspace.sqlite3`. Set `BREACHLAB_HOME` to a private directory outside the checkout to isolate a workspace. Stop the server before backing up the directory.
- Use a trusted computer with protected storage. SQLite metadata and derived data are **unencrypted**. Original bytes can use the optional evidence vault. Locking clears this tab's key. Restart the server to invalidate the temporary launch key. Revoke named keys individually.
- Processing is local unless you confirm an external lookup or request a version check. Keep the server on loopback. Original removal is explicit. There is no automatic retention policy or independent custody attestation.

## Backup and recovery

Stop BreachLab before copying the entire workspace folder. The default is `%USERPROFILE%\.breachlab` on Windows and `~/.breachlab` on Linux or macOS. If you set `BREACHLAB_HOME`, back up that folder instead. Store the copy privately. It includes original evidence, case notes, account grants and logs.

Extract a new release into its own folder and start it with the same workspace location. Check a known case, reopen its notes and verify an evidence digest. To recover, stop the server and point `BREACHLAB_HOME` to a **separate copy** of the saved folder. Preserve the failed workspace for review. Restore with the matching release or a newer one. An older backup may restore accounts that were later revoked. Check the list and revoke any obsolete keys before use.

## Project guides

[Architecture and trust boundaries](ARCHITECTURE.md) · [Development and tests](DEVELOPMENT.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)

## URL and attachment inspection

In Phishing Analysis expand **Inspect a URL or file separately**. Checks stay local and transient. Matching a signature does not prove a file is safe. Set `BREACHLAB_VT_KEY` in the server environment only if licensed for your use. Confirming a lookup sends the selected ASCII domain or SHA-256, API key and network metadata to VirusTotal over HTTPS. That control submits no file contents or complete URLs. The separate Threat Intelligence URL action can share an entire address with explicit confirmation. Read [provider restrictions](https://docs.virustotal.com/reference/public-vs-premium-api) first. Public keys have noncommercial restrictions.

## Evidence and custody

Choose **Forensics**, select a case, choose a file and record its source. Each file can be up to 2 MiB. Supported formats include Windows EVTX, EML, UTF-8 text and syslog, CSV, JSON, JSONL, REG and selected browser SQLite databases. Use a header row with distinct names for CSV. JSON may contain event objects, an array, or an export with an `events` or `Browser History` array. JSONL requires one object per line. Expand a row to verify its bytes again, append a custody note or follow a linked analysis. A mismatch requires independent review. Keep original evidence outside the application.

## Forensic timeline

Select **Forensics → Timeline → Build timeline** after adding sources. Filter by category, time, source or text. Choose a row to inspect its original time, filter by actor, host or indicator, and review potential relationships. Process trees span up to 500 records with PIDs across the case. Times without zones assume UTC. Traditional syslog uses the import year. Missing times sort last. Indexing accepts up to 20,000 events per file, subject to parsing and output limits. Indexing errors leave the source in the inventory. Review warnings and keep the original when splitting larger inputs into documented extracts.

## Virtual network builder

Open **Cyber Range**. Adjust the starter network or remove nodes to build your own. Select a device to edit its CIDR, operating system, services or controls. Connect devices in the side panel, drag nodes on the canvas and choose Save lab or Save copy. The lab selector reopens a saved version. Unsaved edits are discarded when leaving.

## Defensive exercises

Save the starter lab. Scroll to **Defensive exercises**, choose a lesson and run a baseline. Change isolation, access or firewall controls and save. Run again and compare the last 50 results. Events and timestamps are synthetic. No real credentials, targets or traffic are involved.

## Connected investigation reports

In a saved lab choose **Run exercise → Investigate run**. Select a new or existing case. Containment also generates a synthetic email. Open the case in Forensics to review sources and the indexed timeline. Choose **Case report → Edit narrative** to separate observations, hypotheses, uncertainties, conclusions and next steps. Save changes, then export JSON or choose **Print / Save PDF** and your browser’s Save as PDF destination. Reports show up to 500 events, 1,000 event-to-source pairs and 1,000 indicator values. A warning identifies shortened results. Exports contain sensitive data.

## Advanced local features

In the range, select **Custom** and define a source workstation, destination server, required service, availability and hardening goal. Previous runs retain their goals. In the timeline, follow linked event nodes to investigate possible connections. Export a report as plain text from preview mode.

Set `BREACHLAB_INDICATORS` to a trusted local UTF-8 list with one ASCII hostname, HTTP(S) URL or SHA-256 per line. Comments start with `#`. Restart to load changes. Matching is exact by digest or hostname. URL paths are discarded. The list never initiates a fetch. An alert needs independent review.

### Optional local accounts

Activate the project’s virtual environment and open `backend/`. Use `python -m breachlab --analyst NAME` or `python -m breachlab --reviewer NAME` with the same workspace directory as the server. Store the printed key privately. Open the bare loopback URL in a separate browser profile and enter the key. Use `python -m breachlab --accounts` to list names and `python -m breachlab --revoke NAME` to revoke future API access. Named keys persist across restarts. The private server launch link is a separate, full-access credential. Reviewers can read and export **all** case reports including notes. Analysts can change all cases. Keep the terminal and database under a trusted operator’s control.

## Previous 0.2.0 release checks

The 0.2.0 checks covered clean setup on Linux with Python 3.12 and Node 24, Chromium workflows, EVTX input, a 20,000-event index and upgrades from schema 2. The [development guide](DEVELOPMENT.md) describes the tests and optional fixtures. That version's Windows and macOS instructions were untested. The 0.2.0 VirusTotal checks used simulated responses.

## Evidence protection and recovery

From an activated environment in `backend`, stop the server and run `python -m breachlab --backup my-copy.age` to create an encrypted snapshot. Choose a long unique passphrase and store it separately. Set BREACHLAB_HOME to a new, private folder and run `python -m breachlab --restore my-copy.age` to recover. Verify a known case and digest. Never restore untrusted databases. Recovery requires the backup passphrase and, if enabled, the original evidence passphrase. There is no password reset.

Use `python -m breachlab --protect` to encrypt original evidence and subsequent imports. Keep the passphrase. This operation takes an encrypted backup of existing workspaces first. In Forensics, the launch operator can export a verified original as an age file and archive or restore originals. Removing an archived original requires its full ID and affects all cases. It retains the digest, custody history, derived data and backups. This does not securely erase a disk.

Protect the full workspace with OS permissions and disk encryption. The database, analysis text and automatic pre-upgrade copies under `before-upgrade` can contain sensitive plaintext.

## Threat Intelligence

Open **Threat Intelligence**. Choose a type, enter a value and choose **Analyze locally**. Supply an expected domain for a limited lookalike check. Redirects are analyst-supplied or provider history. BreachLab never visits submitted sites. A public PEM yields dates, issuer, names and a fingerprint without chain verification. IP geography describes a network approximately.

Optional server environment variables are `BREACHLAB_VT_KEY` and `BREACHLAB_ABUSEIPDB_KEY`. Keep them in a trusted OS secret manager and supply them to the running process only. Check provider terms before use. Each lookup asks for confirmation. VirusTotal URL reports disclose the entire URL including its query in reversible encoding. Prefer checking just the domain. Lookups save the value and response summary locally. Cache entries last six hours. Offline, cached and live findings are labeled separately. No report means unknown.

## Indicator inventory

In **Threat Intelligence → Indicator inventory**, search by value or classification, filter by type, source and severity, then select an indicator. Review the cases, linked nodes, source IDs and reputation history. Save a label, severity or observation without changing the recorded value. Add a new indicator to correct a value. An offline list match is independent of the analyst's severity rating. Offline lists now also accept IP addresses.

## Artifact views and graph

In Forensics, import a supported file and **Build timeline**. Use Files, Accounts, Browser and Registry as filtered timeline views. The process tree spans the first 500 records with PIDs. In Graph, choose a node, follow its source, or open an event in the timeline. Three reported failures for the same account and host in ten minutes are a low-confidence review lead.

Use Windows Registry Editor 5 or REGEDIT4 text exports in UTF-8 or BOM-marked UTF-16. Key paths and value text are displayed. No binary hive decoding, last-write recovery or UserAssist decoding is performed. Use a consistent, closed copy of Chromium History or Firefox places renamed with a .db or .sqlite extension. Only compatible visits, referrers and selected Chromium downloads are read. WAL sidecars are excluded. The 2 MiB upload limit still applies. Use documented JSON extracts for larger inputs.

## Investigation playbooks and case links

Choose **Link to a case** below a local assessment or saved indicator. Check the analyst context for sensitive information before saving. The case view shows related investigations and playbooks for phishing, attachments, workstation compromise, suspicious logins and malware indicators. Choose a procedure, record findings and save progress before switching. Procedures share the case's Forensics and report pages.

## Scenario versions

Save the lab and select **Custom** to specify the lesson, participants, goal, hint, review notes and service requirements. **Save scenario version** stores the initial network. **Load for editing** uses those rules on the current lab. **Replay saved network** uses the saved topology and original scenario time. Run history records the replay time separately. Web incident, Suspicious sign-ins and Phishing incident are additional synthetic lessons.

## Standalone launcher

Use **Settings → Make an encrypted backup** before changing versions. The optional update check requests only the public version file from GitHub. It does not install anything. Extract each release separately. Your workspace lives outside the application. Keep the old folder until the new installation opens a case and verifies its original.

The browser launcher remembers the folder, analyst display name and optional provider switch. Local account keys remain separate from this launch identity. Open the app with `--setup` to review these settings or restore to an empty folder. Use `--no-browser` to print a one-use link if browser opening fails. Existing protected workspaces ask for the original evidence passphrase on restart. Manage accounts from source as described under Optional local accounts or use the bundled executable with `--manage --accounts` and the desired BREACHLAB_HOME.

## Guided investigation

Choose **Start guided case** on a new dashboard, or **Settings → Restart guided case** at any time. Skip or exit whenever you want. The guide loads synthetic text into an editor. Analyzing it and saving a lab creates persistent records. Use a separate training workspace to keep exercises apart from real cases. Follow the prompts to check a digest, compare containment runs and save your report.

Press Tab to reach **Skip to content**. On the network canvas, use Tab to focus a device, Enter or Space to select it and the arrow keys to move it. Activating a focused connection removes that link.

## Release verification

See [RELEASE.md](RELEASE.md) for installation, verification, rollback and limitations. Linux checks passed with a clean application folder, a real 0.2.0 workspace and encrypted recovery. Check the [native workflow](https://github.com/abdallanicholas-bot/BreachLab-/actions/workflows/native.yml) for platform results on your commit. A Windows Server runner exercises the Windows build. Windows 10 and 11 desktop installation and macOS security prompts require separate testing.
