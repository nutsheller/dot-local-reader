from pathlib import Path
import json,os,re,sys,threading,time
run=Path(sys.argv[1])
def write(p, data):
    temp=p.with_suffix(p.suffix+'.tmp')
    temp.write_bytes(data)
    temp.replace(p)
def guard():
    while True:
        try: active=time.time()-(run/'heartbeat').stat().st_mtime<12
        except OSError: active=False
        if not active or (run/'stop').exists(): os._exit(0)
        time.sleep(.3)
threading.Thread(target=guard, daemon=True).start()
import numpy as np
from faster_qwen3_tts import FasterQwen3TTS
base=Path(sys.argv[2])
ref=Path(sys.argv[3])
m=FasterQwen3TTS.from_pretrained(str(base),local_files_only=True)
p=m.model.create_voice_clone_prompt(ref_audio=str(ref),x_vector_only_mode=True)
def chunks(t):
    return m.generate_voice_clone_streaming(text=t,language='Chinese',voice_clone_prompt=p,chunk_size=6,do_sample=False,max_new_tokens=500)
for _ in chunks('\u6d4b\u8bd5\u9884\u70ed\u3002'): pass
write(run/'ready',b'1')
while True:
    requests=sorted(run.glob('*.job.json'))
    if not requests:
        time.sleep(.06)
        continue
    req=requests[0]
    if not re.fullmatch('[0-9a-f]{32}\\.job\\.json',req.name):
        time.sleep(.2)
        continue
    key=req.name[:32]
    out=run/key
    out.mkdir(exist_ok=False)
    try:
        data=json.loads(req.read_text(encoding='utf-8-sig'))
        t=data.get('text','')
        if not isinstance(t,str) or not t.strip() or len(t)>240 or time.time()-req.stat().st_mtime>20:
            raise ValueError('invalid or stale request')
        req.unlink()
        count=0
        for i,(pcm,sr,_) in enumerate(chunks(t)):
            assert sr==24000
            raw=(np.clip(np.asarray(pcm)*.45,-1,1)*32767).astype('<i2').tobytes()
            write(out/f'{i:03}.pcm',raw)
            count=i+1
        if not count: raise RuntimeError('empty audio')
        write(out/'done',str(count).encode())
    except Exception:
        req.unlink(missing_ok=True)
        write(out/'error',b'synthesis failed')
