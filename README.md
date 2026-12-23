# BreachLab

BreachLab is a local-first workspace for investigating suspicious email. Inspect a message, keep its original bytes and SHA-256 digest, and link the findings to an incident without sending content to a third party.

**Milestones 0–8 are implemented.** The range uses synthetic events and local policy models. Use a trusted local computer. Named accounts and reviewer access are optional.

| Available now | What you can do |
| --- | --- |
| Dashboard | See counts, review recent cases and follow activity back to a record. A new workspace starts empty. |
| Phishing Analysis | Upload an `.eml` file or paste raw text. Review decoded headers, reported SPF, DKIM and DMARC, body text, defanged web links, attachment metadata and SHA-256 hashes. Export a JSON analysis. |
| Investigations | Start a case from an email or link it to an existing case. Record notes, change status, filter and search. Reopen associated analyses without re-importing. |
| Forensics | Preserve sources, verify digests, record custody and reconstruct a timeline across files. |
| Cyber Range | Edit a virtual topology and replay defensive exercises using saved settings. |
| Reports | Combine findings, evidence, lab history and timelines in JSON or a printable PDF. |
| Settings | Choose local or UTC time, table density and whether to show recent activity. |

## Run locally

Use Git, Python 3.12, Node.js 24 and npm. The following commands clone the project and build the interface. If you already have the repository open, start at the virtual environment step.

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

- The server listens on `127.0.0.1:8000`. Choose another local port with `--port 8010`.
- The default database is `~/.breachlab/workspace.sqlite3`. Set `BREACHLAB_HOME` to a private directory outside the checkout to isolate a workspace. Stop the server before backing up the directory.
- Use a trusted computer with protected storage. SQLite data is **unencrypted**. Locking clears this tab's key. Restart the server to invalidate the temporary launch key. Revoke named keys individually.
- Processing is local unless you confirm an external lookup. Do not expose this development build to a network. There is no in-app deletion, retention policy or independent custody attestation.

## Project guides

[Architecture and trust boundaries](ARCHITECTURE.md) · [Development and tests](DEVELOPMENT.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)

## URL and attachment inspection

In Phishing Analysis expand **Inspect a URL or file separately**. Checks stay local and transient. Matching a signature does not prove a file is safe. Set `BREACHLAB_VT_KEY` in the server environment only if licensed for your use. Confirming a lookup sends the selected ASCII domain or SHA-256, API key and network metadata to VirusTotal over HTTPS. No full URLs or file contents are submitted. Read [provider restrictions](https://docs.virustotal.com/reference/public-vs-premium-api) first. Public keys have noncommercial restrictions.

## Evidence and custody

Choose **Forensics**, select a case, choose a file and record its source. Expand a row to verify its bytes again, append a custody note or follow a linked analysis. A mismatch requires independent review. Keep original evidence outside the application.

## Forensic timeline

Select **Forensics → Timeline → Build timeline** after adding sources. Filter by category, time, source or text. Choose a row to inspect its original time, filter by actor, host or indicator, and review potential relationships. Process trees cover the visible page. Times without zones assume UTC. Traditional syslog uses the import year. Missing times sort last.

## Virtual network builder

Open **Cyber Range**. Adjust the starter network or remove nodes to build your own. Select a device to edit its CIDR, operating system, services or controls. Connect devices in the side panel, drag nodes on the canvas and choose Save lab or Save copy. The lab selector reopens a saved version. Unsaved edits are discarded when leaving.

## Defensive exercises

Save the starter lab. Scroll to **Defensive exercises**, choose a lesson and run a baseline. Change isolation, access or firewall controls and save. Run again and compare the last 50 results. Events and timestamps are synthetic. No real credentials, targets or traffic are involved.

## Connected investigation reports

In a saved lab choose **Run exercise → Investigate run**. Select a new or existing case. Containment also generates a synthetic email. Open the case in Forensics to review sources and the indexed timeline. Choose **Case report → Edit narrative** to separate observations, hypotheses, uncertainties, conclusions and next steps. Save changes, then export JSON or choose **Print / Save PDF** and your browser’s Save as PDF destination. Reports show up to 500 events and 1,000 indicator values. Exports contain sensitive data.

## Advanced local features

In the range, select **Custom** and define a source workstation, destination server, required service, availability and hardening goal. Previous runs retain their goals. In the timeline, follow linked event nodes to investigate possible connections. Export a report as plain text from preview mode.

Set `BREACHLAB_INDICATORS` to a trusted local UTF-8 list with one ASCII hostname, HTTP(S) URL or SHA-256 per line. Comments start with `#`. Restart to load changes. Matching is exact by digest or hostname. URL paths are discarded. The list never initiates a fetch. An alert needs independent review.

### Optional local accounts

From `backend/`, use `python -m breachlab --analyst NAME` or `python -m breachlab --reviewer NAME` with the same workspace directory as the server. Store the printed key privately. Open the bare loopback URL in a separate browser profile and enter the key. Use `python -m breachlab --accounts` to list names and `python -m breachlab --revoke NAME` to revoke future API access. Named keys persist across restarts. The private server launch link is a separate, full-access credential. Reviewers can read and export **all** case reports including notes. Analysts can change all cases. Keep the terminal and database under a trusted operator’s control.
