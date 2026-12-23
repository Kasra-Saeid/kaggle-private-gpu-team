const FOLDER = 'PASTE_FOLDER_ID';
function install() {
  DriveApp.getFolderById(FOLDER).getName();
  const me = Session.getEffectiveUser().getEmail();
  if (!me) throw Error('Email unavailable');
  ScriptApp.getProjectTriggers().filter(t=>t.getHandlerFunction()==='monitor').forEach(t=>ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('monitor').timeBased().everyMinutes(5).create();
  MailApp.sendEmail(me, 'Kaggle monitor installed', 'Watching your project folders every five minutes.');
}
function monitor() {
  const lock=LockService.getScriptLock();
  if (!lock.tryLock(500)) return;
  try {
    const props=PropertiesService.getScriptProperties();
    const folders=DriveApp.getFolderById(FOLDER).getFolders();
    while(folders.hasNext()) {
      const project=folders.next();
      if(!/^project-[a-f0-9]{32}$/.test(project.getName())) continue;
      scanProject(project, props);
    }
  } finally { lock.releaseLock(); }
}
function readRunStatus(f) {
  const name=f.getName();
  try {
    if (/__\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}_Tehran__[a-f0-9]{12}\.zip$/.test(name)) {
      const raw=f.getDescription();
      if (!raw || raw.length>16384) return;
      const d=JSON.parse(raw);
      if (d.archive!==name || !/^train-[a-f0-9]{12}$/.test(d.run) ||
          !name.endsWith('__'+d.run.slice(6)+'.zip') || (d.backup && d.backup!==f.getId())) return;
      return d;
    }
    // Older notebooks still write a small JSON file.
    if (/^train-[a-f0-9]{12}\.json$/.test(name) && f.getSize() && f.getSize()<=16384) {
      const d=JSON.parse(f.getBlob().getDataAsString());
      if (d.run+'.json'===name) return d;
    }
  } catch (_) { return; }
}
function scanProject(project, props) {
    const files=project.getFiles();
    while(files.hasNext()) {
      const d=readRunStatus(files.next());
      if (!d) continue;
      let state=d.state;
      if(state==='running') {
        if(Date.now()/1000-d.updated>2700) state='unknown - no heartbeat for 45 minutes';
        else if(d.warning) state='backup warning';
        else { props.deleteProperty(d.run); continue; }
      }
      if(props.getProperty(d.run)===state) continue;
      const body=[project.getName(),d.archive||d.run,'PyTorch training: '+state,'Epoch: '+d.epoch,'Best score: '+(d.best ?? '-'),
        'Verified Drive epoch: '+(d.saved_epoch ?? 'none'),d.warning||'',d.error||'',
        d.backup?'https://drive.google.com/open?id='+d.backup:'',
        'https://drive.google.com/drive/folders/'+project.getId(),
        'Check Kaggle for final kernel and output status.'].join('\n');
      MailApp.sendEmail(Session.getEffectiveUser().getEmail(),'Kaggle '+(d.archive||d.run)+' | '+state,body);
      props.setProperty(d.run,state);
    }
}
