# BreachLab 0.3.0

December 24, 2026 · Schema 17 · Portable desktop build

## Start here

Choose the archive for your operating system and processor. The [Native packages workflow](https://github.com/abdallanicholas-bot/BreachLab-/actions/workflows/native.yml) keeps the artifacts for each commit. Choose the job for your platform and check its result. GitHub may require sign-in for the outer ZIP. It contains the application archive and its SHA-256 checksum.

| Platform | After extracting the entire application archive |
| --- | --- |
| Windows x64 | Open the BreachLab folder and double-click **BreachLab.exe**. |
| Linux x86-64 | Open the extracted folder and run **BreachLab**. If needed, use `./BreachLab` from that folder. |
| macOS | Use a build for the matching architecture. Open **BreachLab** if your security policy permits it. |

Keep the executable and its folder together. These builds have no publisher signature or Apple notarization. Leave system security controls enabled. A checksum detects changed bytes but cannot authenticate the publisher. The source download is a separate option for developers.

Choose **Start setup** in the browser. Pick a private workspace on an encrypted disk. Set the name used for your audit entries. You can leave provider checks off and work locally. Choose **Launch BreachLab** and try **Start guided case**. Use **Stop BreachLab** in the sidebar when finished. Closing a tab alone leaves the server running.

## Upgrade from 0.2.0

1. Stop the old server. Make a private copy of the entire workspace and retain the old program. Keep both copies outside the installation directory.
2. Extract 0.3.0 into a new program folder. Open the same workspace location, or upgrade a separate copy first. Use the backup option when prompted. Preserve the recovery passphrase separately.
3. The migration writes a checked SQLite snapshot in `before-upgrade` and applies migrations 011 through 017. This snapshot can contain plaintext. Protect the directory even if you also enable evidence encryption.
4. Open a known investigation, verify an original digest and compare notes, report and lab history. Check account access. Keep the old workspace copy until these checks pass.
5. For recovery, open setup with `--setup`, specify a new empty workspace folder and select the trusted backup path. A protected workspace also requires its original evidence passphrase. For rollback, open only the untouched 0.2.0 copy with the old program. Never point the old executable at the upgraded database.

## What changed

- Original evidence can be encrypted. Backups and original exports use the age format. Operators can archive and remove originals while retaining a custody record.
- Threat Intelligence combines local inspection, optional attributed provider reports and the indicator inventory. Cases share sightings and retain analyst decisions.
- Forensics adds Registry exports, selected browser databases, process branches, file and account views and an interactive graph. Five playbooks link review steps to case reports.
- Cyber Range adds synthetic incidents, service controls and replayable scenario versions. A guided case joins all three investigation stages.

## Verification and limits

The source suite includes fresh installation, schema-10 preservation, rollback-copy failure, parser and file limits, access control, evidence checks, mocked provider responses, browser workflows and report exports. Native jobs build on the target OS, unpack to a temporary folder with spaces, then exercise setup, a training email, restart, protected recovery, digest verification, forensic log import, timeline indexing and port release in Chromium. The default-browser call is tested separately using a substitute handler. Consult the job for the exact commit before relying on a platform build. A hosted Windows Server job does not verify Windows 10 or Windows 11, SmartScreen, real default-browser dispatch or enterprise policy.

- The vault encrypts originals. Case text, metadata, derived content and local recovery copies can remain readable. Report exports require separate protection. Keep passphrases safe. There is no reset.
- Workers run under the local OS account. Limits and Python restrictions are not a complete sandbox. Use only trusted workspace databases. Never run suspicious files.
- Threat Intelligence uses passive data. The only provider adapters are VirusTotal and AbuseIPDB. Tests use mocked responses. Redirects are imported or provider-reported. No active site retrieval or certificate chain validation is performed.
- The 2 MiB per-file cap, 20,000-event input cap, processing limits and bounded report and graph views still apply. Use REG text exports and closed, compatible browser databases. Binary Registry hives and browser WAL recovery are outside this release.
- Network behavior and training incidents are simulated. No guest VMs, malware execution or real network activity are part of the range. The guide creates durable practice records only when you choose to save or analyze.
