"""Optional CPU test. Run python -I tests/check_archive.py with torch and requests."""
import sys
from pathlib import Path
import json, io, zipfile, hashlib, re, tempfile
from types import SimpleNamespace
from datetime import datetime, timezone, timedelta

scripts = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(scripts))
import build
with tempfile.TemporaryDirectory() as tmp:
    source = Path(tmp) / "demo.py"
    source.write_bytes((scripts / "demo.py").read_bytes())
    build.build(source, tmp, Path(tmp), experiment_name="linear-sum-adam")
    cells = json.loads(source.with_suffix(".ipynb").read_text())["cells"]
exec(''.join(cells[0]['source']))
assert EXPERIMENT_NAME == "linear-sum-adam"
clock = datetime(2026,12,23,9,1,2,tzinfo=timezone(timedelta(hours=3,minutes=30)))
tehran_now = lambda: clock

class MemoryDrive(Drive):
    def __init__(self):
        self.folder='test'
        self.ids={}
        self.files={}
    def check_folder(self):
        assert self.folder == "test"

    def call(self,method,url,**kw):
        def response(data): return SimpleNamespace(json=lambda:data)
        if method=='POST' and url==ROOT:
            meta=kw['json']
            assert meta['parents']==['test']
            assert meta['mimeType']=='application/zip'
            fid=str(len(self.files))
            self.files[fid]=dict(name=meta["name"],versions=[])
            return response(dict(id=fid))
        if method=='GET' and '/about?' in url:
            return response(dict(storageQuota=dict(usage=0)))
        if method=='PATCH' and 'uploadType=resumable' in url:
            fid=url.split('?')[0].split('/')[-1]
            return SimpleNamespace(headers={'Location':'https://www.googleapis.com/session/'+fid})
        fid=url.split('/')[-1]
        if method=='PUT':
            raw=kw['data']
            self.files[fid]['versions'].append(raw)
            return SimpleNamespace(status_code=200,json=lambda:dict(md5Checksum=hashlib.md5(raw).hexdigest()))
        assert method=='PATCH' and url==ROOT+'/'+fid
        self.files[fid]['status']=json.loads(kw['json']['description'])

with tempfile.TemporaryDirectory() as root:
    d=MemoryDrive()
    for i in range(2):
        m=torch.nn.Linear(2,1)
        with Training(m,torch.optim.Adam(m.parameters()),drive=d,root=root) as job:
            assert 'saved_epoch' not in job.info
            job.epoch(1,0.2)
            assert job.info["saved_epoch"]==1
            job.ping(True)
            job.epoch(2,0.5)
            job.sync()
            (job.artifacts/"graphs").mkdir()
            (job.artifacts/"graphs"/"test.csv").write_text("1,2")
            (job.folder/"ignore-me").write_text("ignore")
            job.epoch(3,0.1)
        assert len(d.files)==i+1
        f=d.files[str(i)]
        assert re.fullmatch(r"linear-sum-adam__2026-12-23_09-01-02_Tehran__[0-9a-f]{12}\.zip",f['name'])
        assert f['status']['archive']==f['name'] and f['status']['saved_epoch']==3
        assert f['status']['state']=='finished' and f['status']['backup']==str(i)
        assert len(f['versions'])==4
        for epoch,raw in enumerate(f['versions']):
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                assert z.testzip() is None
                assert json.loads(z.read("status.json"))["epoch"]==epoch
                if epoch==3:
                    assert set(z.namelist())=={'config.json','last.pt','best.pt','metrics.csv','results.json','status.json','artifacts/graphs/test.csv'}
                    assert json.loads(z.read('results.json'))['best']==0.5
    assert len(set(f['name'] for f in d.files.values()))==2
    try:
        with Training(m,torch.optim.Adam(m.parameters()),drive=d,root=root) as job:
            raise ArithmeticError()
    except ArithmeticError: pass
    assert len(d.files)==3 and d.files['2']['status']['state']=='failed'
    assert 'saved_epoch' not in d.files['2']['status']
    print('PASS one Drive file per run, same-second reruns, ZIP content, heartbeat, early failure')
