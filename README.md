# Kaggle Private GPU Team

**Train a PyTorch model on a Kaggle GPU, shut down your laptop, and get an email when training finishes or reports an error.** This Codex skill uses your own Kaggle and Google accounts. Install it once and reuse it across projects.

[Install with one Codex prompt](#install-with-one-codex-prompt) · [Set up email alerts](#3-optional-email-alerts) · [Resume training](#training-and-recovery)

## How it works

Codex builds a notebook from your training code. You review it, import it into a **private Kaggle notebook**, enable GPU and Internet access, attach your Drive secret, and choose **Save Version → Save & Run All**. Kaggle runs the saved version in the background.

```mermaid
flowchart TD
    A["Codex prepares your notebook"] -->|"You review and launch it"| B["Private GPU training on Kaggle"]
    B -->|"Updates one ZIP per run"| C[("Google Drive<br/>One folder per project")]
    C -->|"Latest verified checkpoint"| D["Resume training later"]
    C -->|"Run status"| E["Google Apps Script<br/>Checks every 5 minutes"]
    E --> F["Email alerts<br/>Finished, failed or missing updates"]
```

**When can I turn off my laptop?** Once the saved run is active on Kaggle, check that the Drive ZIP contains last.pt and its description shows saved_epoch of at least 1. You can then close Codex and turn off your laptop. Kaggle continues training and Google Apps Script keeps monitoring the run. Kaggle's runtime and GPU limits still apply.

- **Automatic backups.** The first run creates a separate Drive folder for each project. If training stops, you can resume from the last verified checkpoint.
- **Email alerts.** Once enabled, Google Apps Script reads the ZIP description every five minutes. It emails you when training reports completion or failure, warns about backup problems, and flags a run as unknown after 45 minutes without an update. If training stops before it writes the first status update, the monitor cannot send an alert.
- **Simple GPU jobs.** For a standalone Python script, you can skip Google setup. Review the script and approve a private Kaggle run with Internet access disabled. Download the results from Kaggle when the job finishes.

## Install with one Codex prompt

Open Codex on your computer and paste the whole prompt below. It includes the repository link. You can skip the manual installation commands.

```text
Install this skill for my user account so I can use it across projects:
https://github.com/Kasra-Saeid/kaggle-private-gpu-team

Check my OS, prerequisites and existing Codex skills. Reuse a working
installation and connections. Preserve local changes. For a new install,
clone or extract the repository into the active Codex home under
skills/kaggle-private-gpu-team (CODEX_HOME, default ~/.codex).
Verify Codex can discover the skill in a fresh session when possible.
Read SKILL.md and references/setup.md directly and continue in this chat.
Run the bootstrap and checks as needed. Handle the technical steps yourself.

Guide me through Kaggle sign-in one step at a time. Ask whether I want
Google Drive backups and email alerts. For each manual step, tell me what
to click and wait for me to confirm. Leave sign-in and consent to me.
Never ask me to paste secrets into chat. Finish with a no-upload preview,
report what you verified and show me how to use the skill in my next project.
Do not start a GPU job.
```

Approve local installation requests you recognize. Sign in through your own browser. If Codex asks you to restart for skill discovery, open a new session and ask it to continue setup with `$kaggle-private-gpu-team`.

## Requirements

- Codex with local skills and a desktop shell. Use a separate OS account for each person.
- Python 3.11 or newer with pip, venv and Tkinter. Tested locally on Windows with Python 3.13. macOS and Linux desktop commands are provided but untested. A graphical session and a browser are required for setup and the approval dialog.
- Git for cloning, or a ZIP download. Network access to PyPI and Kaggle. A Kaggle account with GPU access and remaining quota for real runs. No local GPU or local PyTorch installation required.
- Optional backups require a Google account with Drive space, Google Cloud project creation privileges, the Drive API and a Desktop OAuth client. Email also requires Apps Script and permission to send mail. The cloud notebook needs PyTorch, requests and Kaggle Secrets.
- [requirements.txt](requirements.txt) lists the local Python dependencies. The bootstrap script installs them in a dedicated virtual environment.

On Windows, use the [Python installer](https://www.python.org/downloads/) with Tcl/Tk, pip and the Python launcher enabled. On macOS, the python.org installer includes Tk. On Debian/Ubuntu install matching python3, python3-venv, python3-pip and python3-tk packages. Check the interpreter version before continuing.

## Manual installation

If Codex already lists this skill (including installs under ~/.agents/skills), skip cloning and use its existing path. Otherwise, copy the HTTPS clone URL from **Code → HTTPS** on this repository. Run one block below. If the destination exists, inspect it first. Never overwrite an unrelated skill.

### Windows PowerShell

```powershell
$codexRoot = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME ".codex" }
$skill = Join-Path $codexRoot "skills/kaggle-private-gpu-team"
$url = Read-Host "Paste the HTTPS clone URL"
git clone -- $url $skill
py -3 -I "$skill/scripts/bootstrap.py"
$python = Join-Path $HOME ".kaggle-private-gpu-team/venv/Scripts/python.exe"
function Invoke-TeamGpu { & $python -I "$skill/scripts/team.py" @args }
Invoke-TeamGpu doctor
```

### macOS or Linux desktop

```bash
skill="${CODEX_HOME:-$HOME/.codex}/skills/kaggle-private-gpu-team"
printf 'Paste the HTTPS clone URL: '
read -r url
git clone -- "$url" "$skill"
python3 -I "$skill/scripts/bootstrap.py"
python="$HOME/.kaggle-private-gpu-team/venv/bin/python"
Invoke-TeamGpu() { "$python" -I "$skill/scripts/team.py" "$@"; }
Invoke-TeamGpu doctor
```

**ZIP option.** Download the repository ZIP and extract the directory containing SKILL.md to the exact skill path above. Skip the URL and clone lines. Run the remaining lines. If Windows has no py launcher, use python in place of py -3 after verifying its version. The shell variables and function last for the current terminal session. In a new terminal, redefine only the Codex root, skill path, interpreter path and function. Codex uses absolute paths and needs no shell function.

The doctor should report the Kaggle version and Tk version. It does not sign in or submit a job. Start a new Codex session. If the skill is missing, restart Codex and check that SKILL.md is directly inside the named folder. See [Codex skill discovery](https://developers.openai.com/codex/skills/).

## Guided setup with Codex

Paste this into Codex in your preferred language.

> Use $kaggle-private-gpu-team to set me up step by step. Check existing connections first. Guide me through Kaggle, then ask whether I want Drive backups and email. Stop before any GPU run.

Codex handles local checks. You handle account selection, browser consent, private files and secrets. Never send a token, OAuth JSON, sign-in URL, clipboard contents or verification code to Codex. The manual equivalent follows.

### 1. Connect Kaggle

1. Run `Invoke-TeamGpu check`. If it reports the correct account, skip login.
2. For a missing login, run `Invoke-TeamGpu login` in your own terminal and authorize your Kaggle account in the browser. If prompted for a verification code, enter it only in that terminal. This command replaces the active login for this skill.
3. Run `Invoke-TeamGpu check` again. It performs a read-only Kaggle request and reports the handle. Confirm it is yours.
4. Run `Invoke-TeamGpu preview YOUR_HANDLE "$skill/scripts/check_gpu.py"` with that handle. Expect private mode, GPU enabled and Internet disabled. This step only previews metadata. No upload or quota use.

For script-only use you are done. To test a real job, replace `preview` with `run`, inspect the code and click approve yourself. Each run gets a new ID. Use `Invoke-TeamGpu status OWNER/SLUG` and `Invoke-TeamGpu output OWNER/SLUG NEW_FOLDER` with the actual run ID. The output directory must be new. Check logs for the GPU name and result 45. If submission is uncertain, check Kaggle before retrying.

### 2. Google setup for optional PyTorch backups

1. In [Google Cloud](https://console.cloud.google.com/), create a dedicated project for this integration. Reuse this one Google Cloud project for all your training projects.
2. Enable the [Google Drive API](https://console.cloud.google.com/apis/library/drive.googleapis.com) in that project.
3. Open [Google Auth Platform](https://console.cloud.google.com/auth/overview). Configure the app name, support email and contact email. For a personal account choose External. While in Testing, add your own email under Audience → Test users.
4. Under Data Access add only `https://www.googleapis.com/auth/drive.file`. Review [Drive scopes](https://developers.google.com/workspace/drive/api/guides/api-specific-auth). Under [Clients](https://console.cloud.google.com/auth/clients), create a **Desktop app** client. Download its JSON to a private location outside any repository.
5. Run `Invoke-TeamGpu drive`. Select the JSON locally, choose your Google account and review consent. Confirm the displayed email. Approve creating **Codex GPU Backups** once. Reconnecting with the same app and account finds the tagged folder again. Keep the dialog open.
6. Disable clipboard history and synchronization before copying a secret. For email, complete the next section first. Otherwise skip directly to the notebook.

### 3. Optional email alerts

Create a private [Apps Script project](https://script.google.com/home/projects/create) under the same account. Click **Copy monitor script** in the local dialog, replace the default script, save, select **install** and run it once. Review permissions carefully. Apps Script uses DriveApp separately from the desktop app and can request broader Drive access. No deployment is needed.

Check for a test email. The trigger scans project folders every five minutes and emails the account running the script. A missing heartbeat for 45 minutes produces an unknown-state alert. A failure before the first status update cannot trigger an alert. Check Kaggle separately for final output. To stop alerts, delete the monitor trigger under Triggers.

### 4. Build a private notebook

Ask Codex to build a demo in a dedicated demo directory. Alternatively, use the following commands from an empty demo directory. For real training replace demo.py with your reviewed training body and pass a stable project root.

Windows PowerShell

```powershell
Copy-Item "$skill/scripts/demo.py" ./demo.py
& $python -I "$skill/scripts/build.py" ./demo.py --project "$PWD" --experiment-name linear-sum-adam
```

macOS or Linux

```bash
cp "$skill/scripts/demo.py" ./demo.py
"$python" -I "$skill/scripts/build.py" ./demo.py --project "$PWD" --experiment-name linear-sum-adam
```

1. In [Kaggle Code](https://www.kaggle.com/code), create a private notebook and import demo.ipynb. Check visibility, GPU and Internet On.
2. Open Add-ons → Secrets. Once per account, create **CODEX_DRIVE**. Use **Copy CODEX_DRIVE secret** in the desktop dialog and paste only into the Secret value field. Save, attach it to this notebook and close the dialog. Clear the clipboard. Any code in an attached notebook can access the secret. Review all cells and dependencies.
3. Run `Invoke-TeamGpu remember-drive` after confirming setup. This saves a local preference for that Kaggle account. Google credentials stay out of the skill. The secret contains a refresh token and is stored in Kaggle Secrets.
4. Optional live test consumes quota. Choose **Save Version → Save & Run All** yourself. The first cloud run creates the project folder automatically. Look for one linear-sum-adam ZIP there. Read its description for live status. At completion expect `saved_epoch` of 3 and, if enabled, email. Verify a backup before relying on it.

## Later projects

> Use $kaggle-private-gpu-team for this project. Reuse my existing accounts, build a private PyTorch notebook with Drive checkpoints, and show me the project folder before I launch it.

- Codex checks your existing login. You only need to attach the existing CODEX_DRIVE to each new trusted notebook and approve its launch. No new Cloud project, OAuth client or email trigger per training project.
- The builder maps each resolved project root to a random ID in a local SQLite database. It embeds only that ID as project identity. Use a stable root even when building from a subdirectory. Different paths with identical names get different IDs. Moving a project, changing machines or losing the database creates a new mapping. Reusing the same path for unrelated work reuses its ID.
- The first cloud run creates **Codex GPU Backups / project-&lt;ID&gt;**. Subsequent runs find that subfolder by its private app tag. Each run has its own status and archives. Keep the default folder name for the email monitor. Build a fresh notebook for each project. Copying a notebook preserves its old ID.
- Start the first run of a project once. If concurrent creation produces duplicate folders, stop and review them before retrying. Never delete the only copy of a checkpoint.

### Shared folders

New folders inherit their parent's permissions. Review sharing in Drive. Other people may see or change weights, configuration, status and logs. Do not restore files that others could have modified without verifying them independently.

- **Shared root.** The desktop Drive dialog warns you and defaults to No. A Yes authorizes that root and all its project subfolders for future runs with this secret, even if membership changes. If you share the root later, run `Invoke-TeamGpu drive` again, review the warning, and update CODEX_DRIVE. No permissions are changed by this tool.
- **Individually shared project under a private root.** The notebook warns and blocks writes without matching approval. To consent, open that project folder in Drive, review access, copy only the folder ID after `/folders/` and save it as **CODEX_SHARED_FOLDER** in Kaggle Secrets. Attach it only to that project's trusted notebook. A different folder ID will not work. Detach it to withdraw approval. To avoid approving, make the folder private yourself or skip cloud backup.
- An unattended run cannot display a desktop dialog. Missing approval can prevent startup or leave new checkpoints only in Kaggle. Resolve the warning before starting a new run. Never assume a failed upload was saved.

## Training and recovery

Start with [demo.py](scripts/demo.py). Use `Training(model, optimizer, scheduler, scaler, config=...)` as a context manager. Call `job.ping()` during long loops and `job.epoch(epoch, score, loss=...)` after each completed epoch, starting at 1. Higher scores win. Negate loss for minimization.

Codex chooses a short English name from the task, model and variant when building the notebook. For manual builds, pass `--experiment-name` with up to 72 lowercase ASCII letters, digits and separating hyphens. Keep names free of private information. No external AI key is needed.

For example, `linear-sum-adam__2026-12-23_21-43-19_Tehran__a1b2c3d4e5f6.zip` includes the Tehran start time and a unique run ID. Each new training run creates one ZIP in the project folder, even on a same-second rerun. The initial ZIP contains configuration and status only. All later saves update the same file. The ZIP contains status.json from the snapshot, metrics, checkpoints, final results on exit and training.log if supplied. Write extra reviewed outputs under `job.artifacts` before exit, for example `fig.savefig(job.artifacts / "loss.png")`. Files elsewhere in the workspace are excluded.

**Upgrading existing projects.** Rebuild notebooks with the updated helper. For existing email alerts, keep the current FOLDER constant and install function in Apps Script. Replace everything from `function monitor()` onward in the original team script with the corresponding section of [Monitor.gs](scripts/Monitor.gs) and save. Keep the existing trigger. The new monitor also reads legacy JSON files. The old monitor cannot detect new ZIPs.

Checkpoint sync occurs after the first epoch, at completed epochs after roughly 15 minutes and on normal context exit. The limit is 2.4 GB per archive with 1.5 GB extra Drive headroom. Older runs and file revisions may use additional storage. Never put secrets in logs or configuration.

To resume, use the verified ZIP linked from the email or identified by saved_epoch in its Drive description. Extract it into a new trusted directory and attach it privately in Kaggle. Recreate the same model, optimizer, scheduler and scaler. Inside the context use `start = job.restore(folder)` and continue from start. Mid-epoch progress, data loader state and NumPy state are not restored.

## Maintenance and troubleshooting

- Local state lives in `~/.kaggle-private-gpu-team/` outside the skill and project repositories. Keep this directory private. It includes the virtual environment, isolated Kaggle credentials, per-account setup markers and project mappings. Never sync or commit it.
- For missing packages rerun bootstrap with `--repair`. For a failed account check, verify connectivity before renewing only the affected login. Temporary Google authorizations can expire after seven days in External Testing. See [Google token expiration](https://developers.google.com/identity/protocols/oauth2#expiration). Reconnect with the same client and replace the secret if needed.
- To disconnect, revoke the relevant account grants, remove the Kaggle Secrets and stop the Apps Script trigger. [Google connections](https://myaccount.google.com/connections) lists Google grants. `Invoke-TeamGpu forget-drive` clears only the local setup marker.
- To update a Git installation, review upstream changes, then run `git -C "$skill" pull --ff-only` and rerun bootstrap. Existing credentials and project mappings are separate.
- To run offline tests from the repository root use the dedicated interpreter with `-I -B -m unittest discover -s tests -v`. They simulate external services. They do not verify live permissions, email delivery or GPU allocation.
