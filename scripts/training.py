"""Append trusted training code below this file in a private Kaggle notebook."""
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import csv, hashlib, json, os, random, time, uuid, zipfile
from pathlib import Path
import requests
import torch

ROOT = "https://www.googleapis.com/drive/v3/files"
# Codex sets this when building the notebook. Each execution gets its own timestamp and ID.
EXPERIMENT_NAME = globals().get("EXPERIMENT_NAME")

def experiment_slug(name):
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:72].rstrip("-")
    if not slug:
        raise ValueError("Use a short descriptive experiment name in English")
    return slug

def tehran_now():
    try:
        tz = ZoneInfo("Asia/Tehran")
    except ZoneInfoNotFoundError:
        tz = timezone(timedelta(hours=3, minutes=30))
    return datetime.now(tz)

class Drive:
    def __init__(self):
        from kaggle_secrets import UserSecretsClient
        self.auth = json.loads(UserSecretsClient().get_secret("CODEX_DRIVE"))
        self.folder = self.auth.pop("folder")
        self.shared_approval = self.auth.pop("shared_approval", None)
        self.warned = False
        if not re.fullmatch("[a-zA-Z0-9_-]+", self.folder):
            raise ValueError("Invalid folder ID")
        self.until = 0
        self.ids = {}
        self.root = self.folder
        self.approved_project = None
        self.check_folder()
        self.folder = self.project_folder(PROJECT_ID)
        self.check_folder()

    def project_folder(self, project):
        if not re.fullmatch("[a-f0-9]{32}", project):
            raise ValueError("Invalid project")
        query = (f"'{self.root}' in parents and trashed=false and "
                 "mimeType='application/vnd.google-apps.folder' and "
                 f"appProperties has {{ key='teamProject' and value='{project}' }}")
        def find():
            result = self.call("GET", ROOT, params={"q": query, "spaces": "drive",
                               "fields": "nextPageToken,files(id)"}).json()
            if result.get("nextPageToken") or len(result["files"]) > 1:
                raise RuntimeError("Ambiguous project folders. Review duplicates in Drive.")
            return result["files"]
        matches = find()
        if not matches:
            self.call("POST", ROOT, json={"name": "project-" + project,
                      "parents": [self.root], "mimeType": "application/vnd.google-apps.folder",
                      "appProperties": {"teamProject": project}})
            matches = find()
        if not matches:
            raise RuntimeError("Could not verify project folder. Check Drive before retrying.")
        return matches[0]["id"]

    def call(self, method, url, **kw):
        if time.monotonic() >= self.until:
            r = requests.post("https://oauth2.googleapis.com/token", data=self.auth, timeout=30)
            if not r.ok: raise RuntimeError("Drive authentication failed")
            token = r.json()
            self.header = {"Authorization":"Bearer "+token["access_token"]}
            self.until = time.monotonic()+token["expires_in"]-120
        r = requests.request(method,url,headers={**self.header,**kw.pop("headers",{})},timeout=90,**kw)
        if not r.ok: raise RuntimeError("Drive HTTP "+str(r.status_code))
        return r

    def check_folder(self):
        meta = self.call("GET", ROOT + "/" + self.folder,
                         params={"fields":"shared,trashed,ownedByMe,mimeType,parents"}).json()
        if (not isinstance(meta.get("shared"), bool) or meta.get("trashed") is not False
                or not meta.get("ownedByMe")
                or meta.get("mimeType") != "application/vnd.google-apps.folder"):
            raise RuntimeError("Cannot verify your backup folder")
        if self.folder != self.root and meta.get("parents") != [self.root]:
            raise RuntimeError("Project folder moved. Check Drive.")
        if meta["shared"]:
            if not self.warned:
                print("Warning: other people may access the shared backup folder.")
                self.warned = True
            if self.shared_approval == self.root:
                return
            if self.folder == self.root:
                raise PermissionError("Root shared. Review sharing via team.py drive and update CODEX_DRIVE.")
            if self.approved_project != self.folder:
                print("Review project sharing. To approve, attach CODEX_SHARED_FOLDER with its Drive folder ID.")
                try:
                    from kaggle_secrets import UserSecretsClient
                    self.approved_project = UserSecretsClient().get_secret("CODEX_SHARED_FOLDER")
                except Exception:
                    self.approved_project = None
                if self.approved_project != self.folder:
                    raise PermissionError("Shared project folder needs approval")

    def file(self,name):
        if name not in self.ids:
            self.ids[name]=self.call("POST",ROOT,json={"name":name,"parents":[self.folder],"mimeType":"application/zip"}).json()["id"]
        return self.ids[name]

    def status(self,info):
        self.check_folder()
        # Updating metadata leaves the ZIP bytes untouched. Monitor.gs reads this field.
        fid = self.ids[info["archive"]]
        self.call("PATCH", ROOT+"/"+fid, json={"description":json.dumps(info)})

    def upload(self,name,path):
        self.check_folder()
        size=path.stat().st_size
        if size>2_400_000_000: raise RuntimeError("Archive exceeds 2.4 GB")
        q=self.call("GET","https://www.googleapis.com/drive/v3/about?fields=storageQuota").json()["storageQuota"]
        if int(q.get("limit",10**18))-int(q["usage"])<size+1_500_000_000:
            raise RuntimeError("Insufficient Drive headroom")
        fid=self.file(name)
        url=ROOT.replace("/drive/","/upload/drive/")+"/"+fid+"?uploadType=resumable&fields=id,md5Checksum,size"
        session=self.call("PATCH",url,json={},headers={"X-Upload-Content-Type":"application/zip","X-Upload-Content-Length":str(size)}).headers["Location"]
        from urllib.parse import urlsplit
        if urlsplit(session).hostname!="www.googleapis.com" or urlsplit(session).scheme!="https":
            raise RuntimeError("Unexpected upload host")
        digest=hashlib.md5()
        with path.open("rb") as f:
            while block:=f.read(8*1024**2):
                end=f.tell()
                digest.update(block)
                r=self.call("PUT",session,data=block,allow_redirects=False,headers={"Content-Range":f"bytes {end-len(block)}-{end-1}/{size}"})
                if end<size and (r.status_code!=308 or r.headers.get("Range")!=f"bytes=0-{end-1}"):
                    raise RuntimeError("Incomplete upload")
        if r.status_code not in (200,201) or r.json().get("md5Checksum")!=digest.hexdigest():
            raise RuntimeError("Archive verification failed")
        return fid

class Training:
    def __init__(self,model,optimizer,scheduler=None,scaler=None,*,experiment_name=None,config=None,drive=None,root="/kaggle/working"):
        self.parts=dict(model=model,optimizer=optimizer,scheduler=scheduler,scaler=scaler)
        started = tehran_now()
        name = experiment_slug(experiment_name or EXPERIMENT_NAME or
                               f"{type(model).__name__}-{type(optimizer).__name__}")
        uid = uuid.uuid4().hex[:12]
        self.archive_name = f"{name}__{started:%Y-%m-%d_%H-%M-%S}_Tehran__{uid}.zip"
        self.folder=Path(root)/("train-"+uid)
        self.folder.mkdir(parents=True)
        self.info=dict(run=self.folder.name,state="running",epoch=0,backup=None,
                       experiment=name,started_at=started.isoformat(timespec="seconds"),archive=self.archive_name)
        self.drive=drive if drive is not None else Drive()
        self.best=float("-inf")
        self.last_sync=self.last_ping=0
        self.artifacts = self.folder/"artifacts"
        self.artifacts.mkdir()
        (self.folder/"config.json").write_text(json.dumps(config or {},ensure_ascii=False),encoding="utf8")

    def ping(self,force=False):
        if force or time.time()-self.last_ping>=300:
            self.info["updated"]=int(time.time())
            (self.folder/"status.json").write_text(json.dumps(self.info))
            try:
                self.drive.status(self.info)
                self.last_ping=time.time()
            except Exception:
                print("Drive status unavailable")
                if not self.last_ping: raise RuntimeError("Initial Drive check failed") from None

    def __enter__(self):
        print("Drive ZIP:", self.archive_name, flush=True)
        self.sync()
        return self

    def epoch(self,n,score,**metrics):
        # Higher scores win. Use negative validation loss for minimization.
        score=float(score)
        if not __import__('math').isfinite(score): raise ValueError("Invalid score")
        with (self.folder/"metrics.csv").open("a",newline="") as f:
            w=csv.writer(f)
            if not f.tell(): w.writerow(["epoch","score",*metrics])
            w.writerow([n,score,*map(float,metrics.values())])
        tmp=self.folder/"saving.tmp"
        if score>self.best:
            torch.save(self.parts["model"].state_dict(),tmp)
            tmp.replace(self.folder/"best.pt")
            self.best=score
        state={k:v.state_dict() for k,v in self.parts.items() if v is not None}
        state.update(epoch=n,best=self.best,rng=torch.get_rng_state(),python_rng=random.getstate(),
                     cuda=torch.cuda.get_rng_state_all() if torch.cuda.is_available() else [])
        torch.save(state,tmp)
        tmp.replace(self.folder/"last.pt")
        self.info.update(epoch=n,best=self.best)
        if time.time()-self.last_sync>=900: self.sync()
        else: self.ping()

    def sync(self):
        archive=self.folder/"snapshot.tmp"
        try:
            with zipfile.ZipFile(archive,"w",allowZip64=True) as z:
                for name in ("last.pt","best.pt","metrics.csv","config.json","results.json","training.log"):
                    if (self.folder/name).is_file(): z.write(self.folder/name,name)
                for path in sorted(self.artifacts.rglob("*")):
                    if path.is_symlink() or not path.resolve().is_relative_to(self.artifacts.resolve()):
                        raise ValueError("Artifacts must be local files")
                    if path.is_file(): z.write(path,path.relative_to(self.folder))
                snapshot = {k:self.info[k] for k in ("run","archive","experiment","started_at","state","epoch","best","error") if k in self.info}
                snapshot["updated"] = int(time.time())
                z.writestr("status.json",json.dumps(snapshot,indent=2))
            for attempt in range(3):
                try:
                    fid=self.drive.upload(self.archive_name,archive)
                    self.info.pop("warning",None)
                    self.info["backup"]=fid
                    if (self.folder/"last.pt").is_file():
                        self.info["saved_epoch"]=self.info["epoch"]
                        self.last_sync=time.time()
                    elif self.info["state"]!="running":
                        self.info["warning"]="No completed epoch"
                    break
                except Exception as e:
                    self.info["warning"]="Drive upload failed: "+type(e).__name__
                    if attempt<2: time.sleep(2**attempt)
                    else: print(self.info["warning"])
        finally:
            archive.unlink(missing_ok=True)
        self.ping(True)

    def restore(self,folder):
        import shutil
        folder=Path(folder)
        state=torch.load(folder/"last.pt",map_location="cpu",weights_only=True)
        for k,v in self.parts.items():
            if v is not None: v.load_state_dict(state[k])
        torch.set_rng_state(state["rng"])
        random.setstate(state["python_rng"])
        if state["cuda"] and torch.cuda.is_available(): torch.cuda.set_rng_state_all(state["cuda"])
        self.best=state["best"]
        for name in ("best.pt","metrics.csv","last.pt"): shutil.copyfile(folder/name,self.folder/name)
        self.info.update(epoch=state["epoch"],best=self.best)
        return state["epoch"]+1

    def __exit__(self,kind,exc,tb):
        self.info["state"]="failed" if kind else "finished"
        if kind: self.info["error"]=kind.__name__
        (self.folder/"results.json").write_text(json.dumps({k:self.info.get(k) for k in ("state","epoch","best","error")}))
        try: self.sync()
        except Exception as e:
            self.info["warning"]="Snapshot failed: "+type(e).__name__
            print(self.info["warning"])
            self.ping(True)
