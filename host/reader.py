import json, os, queue, re, shutil, struct, subprocess, sys, time, uuid
from pathlib import Path
from threading import Thread, Lock
HERE=Path(__file__).resolve().parent
from audio import Audio

flags=subprocess.CREATE_NO_WINDOW
jobs=queue.Queue(16)
accepted_ids=set()
wire_lock=Lock()
closed=False
root=None; proc=None; audio=None
def send(state, **fields):
 data=json.dumps({'state':state, **fields}).encode()
 try:
  with wire_lock: sys.stdout.buffer.write(struct.pack('=I',len(data))+data);sys.stdout.buffer.flush()
 except OSError: pass
def receive():
 global closed
 try:
  while True:
   header=sys.stdin.buffer.read(4)
   if len(header)!=4:break
   size=struct.unpack('=I',header)[0]
   if not 1<=size<=65536:break
   raw=sys.stdin.buffer.read(size)
   if len(raw)!=size:break
   try: m=json.loads(raw)
   except (ValueError, UnicodeError): continue
   if not isinstance(m,dict): continue
   if m=={'ping':True}:send('pong');continue
   if m=={'warm':True}:
    try:jobs.put_nowait(None)
    except queue.Full:send('error')
    continue
   t=m.get('text'); id=m.get('id')
   if isinstance(t,str) and t.strip() and isinstance(id,str) and len(t)<=12000 and len(id)<=200:
    if id in accepted_ids:
     send('queued',id=id)
     continue
    try:
     jobs.put_nowait((id,t))
     if len(accepted_ids)>=2048:accepted_ids.pop()
     accepted_ids.add(id)
     send('queued',id=id)
    except queue.Full:send('queue_full',id=id)
 finally:closed=True
def heartbeat():
 if root: (root/'heartbeat').touch()
def start():
 global root,proc
 free=subprocess.check_output(['nvidia-smi','--query-gpu=memory.free','--format=csv,noheader,nounits'],creationflags=flags,text=True,timeout=8)
 if int(free.splitlines()[0].strip())<3200:raise RuntimeError('low VRAM')
 config=json.loads((HERE/'local-config.json').read_text(encoding='utf-8-sig'))
 wsl=['wsl.exe','-d',config['distro'],'--']
 def linux_path(p):
  return subprocess.check_output(wsl+['wslpath','-a','-u',str(p)],creationflags=flags,encoding='utf-8',timeout=20).strip()
 worker_path=linux_path(HERE/'worker.py')
 ref_path=linux_path(Path(config['reference']))
 # Interchange files live temporarily next to the host so WSL can access them.
 root=HERE/('run-'+uuid.uuid4().hex);root.mkdir();heartbeat()
 with open(os.devnull,'wb') as log:
  proc=subprocess.Popen(wsl+['env','HF_HUB_OFFLINE=1','TRANSFORMERS_OFFLINE=1',
   config['wsl_python'],'-u',worker_path,linux_path(root),config['model'],ref_path],
   stdout=log,stderr=log,creationflags=flags)
 lim=time.monotonic()+65
 while not closed and proc.poll() is None and time.monotonic()<lim:
  heartbeat()
  if (root/'ready').exists():send('ready');return
  time.sleep(.12)
 raise RuntimeError('warmup did not finish')
def pieces(t):
 t=re.sub(r'\s+',' ',t).strip()
 while len(t)>160:
  window=t[:160]
  # Prefer a complete sentence over a comma close to the limit.
  candidates=[]
  for match in re.finditer(r'[\u3002\uff01\uff1f!?\uff1b;\uff0c,\uFF1A:\u3001. ]',window):
   k=match.end()
   if k<60:continue
   mark=match.group()
   if mark=='.' and 1<k<len(t) and t[k-2].isascii() and t[k-2].isalnum() and t[k].isascii() and t[k].isalnum():continue
   strength=3 if mark in '\u3002\uff01\uff1f.!?' else 2 if mark in '\uff1b;' else 1 if mark!=' ' else 0
   candidates.append((strength,k))
  cut=max(candidates)[1] if candidates else 160
  yield t[:cut].strip()
  t=t[cut:].lstrip()
 if t:yield t
def read_text(t,id=None):
 global audio
 announced=False
 if proc is None:start()
 for segment in pieces(t):
  if closed:return
  key=uuid.uuid4().hex; out=root/key; target=root/(key+'.job.json')
  tmp=root/(key+'.tmp');tmp.write_text(json.dumps({'text':segment}),encoding='utf8');os.replace(tmp,target)
  k=0;finished=False;lim=time.monotonic()+80
  while not closed and proc.poll() is None and time.monotonic()<lim:
   heartbeat()
   if (out/'error').exists():raise RuntimeError('synthesis failed')
   f=out/f'{k:03}.pcm'
   if f.exists():
    if audio is None:audio=Audio()
    audio.push(f.read_bytes());f.unlink();k+=1
    if not announced and id is not None:send('playing',id=id);announced=True
   elif (out/'done').exists() and k>=int((out/'done').read_text()):finished=True;break
   if audio:audio.pump()
   time.sleep(.05)
  if not closed and not finished:raise RuntimeError('synthesis ended before all audio arrived')
def main():
 Thread(target=receive,daemon=True).start()
 try:
  while not closed:
   heartbeat()
   if audio:audio.pump()
   try:t=jobs.get(timeout=.18)
   except queue.Empty:continue
   try:
    if t is None:
     if proc is None:start()
    else:
     id,phrase=t;read_text(phrase,id)
     if not closed:send('done',id=id)
   except Exception:send('error'); break
 finally:
  if root:(root/'stop').touch()
  if audio:audio.close()
  if proc:
   try:proc.wait(timeout=10)
   except subprocess.TimeoutExpired:proc.terminate()
  if root and root.resolve().parent==HERE and re.fullmatch(r'run-[0-9a-f]{32}',root.name):
   shutil.rmtree(root,ignore_errors=True)
if __name__=='__main__':main()
