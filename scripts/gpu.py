from pathlib import Path
import sys, json, subprocess, tempfile, re, secrets
import tkinter as tk
from tkinter.scrolledtext import ScrolledText



def approve(path, ref, code):
    win=tk.Tk()
    win.title('Kaggle | Private GPU')
    tk.Label(win,text=f'{ref}\n{path}\nUpload this script + metadata to Kaggle once? GPU quota may be used.\nPrivate | Internet off | No attached datasets',wraplength=740).pack()
    view=ScrolledText(win,width=95,height=24)
    view.insert('1.0',code)
    view.configure(state='disabled')
    view.pack(fill='both',expand=True)
    ok=[]
    tk.Button(win,text='Cancel',command=win.destroy).pack(side='left',padx=20,pady=12)
    tk.Button(win,text='Approve one upload and GPU run',command=lambda:(ok.append(True),win.destroy())).pack(side='right',padx=20)
    win.bind('<Escape>',lambda e:win.destroy())
    win.mainloop()
    return bool(ok)

def run(owner,filename,preview=False):
    if not re.fullmatch('[a-z0-9_]{1,50}',owner): raise SystemExit('Invalid Kaggle username')
    path=Path(filename).resolve(strict=True)
    if path.suffix.lower()!='.py': raise SystemExit('Python scripts only')
    code=path.read_bytes().decode('utf-8-sig')
    if '\0' in code: raise SystemExit('Invalid script')
    compile(code,str(path),'exec')
    uid=secrets.token_hex(8)
    ref=owner+'/codex-gpu-'+uid
    meta=dict(id=ref,title='Codex GPU '+uid,code_file='main.py',language='python',kernel_type='script',is_private=True,enable_gpu=True,enable_internet=False,dataset_sources=[],competition_sources=[],kernel_sources=[])
    print(json.dumps(meta),flush=True)
    if preview: return
    if not approve(path,ref,code): raise SystemExit('Cancelled before upload')
    with tempfile.TemporaryDirectory() as folder:
        dest=Path(folder)
        (dest/'main.py').write_bytes(code.encode())
        (dest/'kernel-metadata.json').write_text(json.dumps(meta),encoding='utf8')
        subprocess.run([sys.executable,'-I','-m','kaggle','kernels','push','-p',folder],cwd=folder,check=True)
