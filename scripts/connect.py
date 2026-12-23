"""Interactive Google setup. Do not log OAuth responses or write tokens to disk."""
import json
import re
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from google.auth.transport.requests import AuthorizedSession
from google_auth_oauthlib.flow import InstalledAppFlow

ROOT = "https://www.googleapis.com/drive/v3/files"
FOLDER_TYPE = "application/vnd.google-apps.folder"
LABEL = "Codex GPU Backups"
TAG = "kaggleTeamBackups"
FIELDS = "id,name,mimeType,trashed,shared,ownedByMe"


def desktop_config(path):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))["installed"]
    if (not data["client_id"].endswith(".apps.googleusercontent.com")
            or not data["client_secret"]
            or data["auth_uri"] != "https://accounts.google.com/o/oauth2/auth"
            or data["token_uri"] != "https://oauth2.googleapis.com/token"):
        raise ValueError("Invalid desktop client")
    return {"installed": {key: data[key] for key in
                          ("client_id", "client_secret", "auth_uri", "token_uri")}}


def folder_id(session):
    query = (f"trashed=false and mimeType='{FOLDER_TYPE}' and 'me' in owners "
             f"and appProperties has {{ key='{TAG}' and value='v1' }}")
    reply = session.get(ROOT, params={"q": query, "spaces": "drive",
                        "fields": f"nextPageToken,files({FIELDS})"}, timeout=30)
    reply.raise_for_status()
    result = reply.json()
    folders = result["files"]
    if len(folders) > 1 or result.get("nextPageToken"):
        raise ValueError("Ambiguous backup folder")
    if folders:
        item = folders[0]
    else:
        if not messagebox.askyesno("Drive", f"Create a private {LABEL} folder in My Drive?"):
            raise SystemExit("Cancelled")
        reply = session.post(ROOT, params={"fields": FIELDS}, timeout=30,
                             json={"name": LABEL, "mimeType": FOLDER_TYPE,
                                   "appProperties": {TAG: "v1"}})
        reply.raise_for_status()
        item = reply.json()
    if (item.get("trashed") is not False or not isinstance(item.get("shared"), bool)
            or not item.get("ownedByMe") or item["mimeType"] != FOLDER_TYPE
            or not re.fullmatch(r"[a-zA-Z0-9_-]+", item["id"])):
        raise ValueError("Folder privacy check failed")
    if item["shared"]:
        approved = messagebox.askyesno(
            "Shared Drive folder",
            f"'{item['name']}' is shared. Review its access in Drive first. "
            "Other people may read or modify checkpoints, settings, logs and status. "
            "Allow backups to this shared folder and ALL project subfolders for future runs using this secret, "
            "even if membership changes?",
            icon="warning", default="no")
        if not approved:
            raise SystemExit("Shared folder declined. No secret generated.")
    return item["id"], item["shared"]


def setup(root):
    path = filedialog.askopenfilename(title="Your Google Desktop OAuth JSON",
                                      filetypes=[("JSON", "*.json")])
    if not path:
        return
    flow = InstalledAppFlow.from_client_config(desktop_config(path),
            ["https://www.googleapis.com/auth/drive.file"], autogenerate_code_verifier=True)
    creds = flow.run_local_server(host="127.0.0.1", port=0, prompt="select_account consent",
            access_type="offline", authorization_prompt_message=None, timeout_seconds=600)
    if not creds.refresh_token:
        raise ValueError("No offline access")
    with AuthorizedSession(creds) as session:
        info = session.get("https://www.googleapis.com/drive/v3/about",
                           params={"fields": "user(emailAddress)"}, timeout=30)
        info.raise_for_status()
        email = info.json()["user"]["emailAddress"]
        if not messagebox.askyesno("Verify Google account", f"Use {email} for backups?"):
            return
        folder, shared = folder_id(session)
    secret = json.dumps(dict(client_id=creds.client_id, client_secret=creds.client_secret,
                        refresh_token=creds.refresh_token, grant_type="refresh_token", folder=folder,
                        shared_approval=folder if shared else None))
    monitor = Path(__file__).with_name("Monitor.gs").read_text(encoding="utf-8-sig")
    monitor = monitor.replace("PASTE_FOLDER_ID", folder)
    root.deiconify()
    root.title("Private Drive setup")
    tk.Label(root, text="Disable clipboard history and sync first.\nPaste the secret only into Kaggle Secrets. Close when done.").pack(padx=18, pady=12)

    def copy(value):
        root.clipboard_clear()
        root.clipboard_append(value)

    def close():
        try:
            if root.clipboard_get() == secret:
                root.clipboard_clear()
        except tk.TclError:
            pass
        root.destroy()

    tk.Button(root, text="Copy monitor script", command=lambda: copy(monitor)).pack()
    tk.Button(root, text="Copy CODEX_DRIVE secret", command=lambda: copy(secret)).pack(pady=10)
    root.protocol("WM_DELETE_WINDOW", close)
    root.mainloop()


if __name__ == "__main__":
    window = tk.Tk()
    window.withdraw()
    try:
        setup(window)
    except Exception:
        messagebox.showerror("Drive setup failed",
            "Check Desktop JSON, Drive API, test user, consent, network and folder privacy. "
            "Keep only one active backup folder for this app.")
        raise SystemExit(1) from None
