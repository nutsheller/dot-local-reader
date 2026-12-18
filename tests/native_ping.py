"""Test the compiled host, extension-origin restriction and Python bridge.
Uses a temp directory and does not register an Edge host or warm the model.
"""
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

with TemporaryDirectory() as tmp:
    path = Path(tmp)
    for name in ('Host.cs', 'reader.py', 'audio.py'):
        shutil.copyfile(Path(__file__).resolve().parents[1] / 'host' / name, path / name)
    origin = 'chrome-extension://' + 'a'*32 + '/'
    (path/'extension-origin.txt').write_text(origin, encoding='utf-8')
    (path/'windows-python.txt').write_text(sys.executable, encoding='utf-8')
    exe = path/'DotLocalReader.exe'
    csc = Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    subprocess.run([str(csc), '/nologo', '/target:exe', '/out:'+str(exe), str(path/'Host.cs')],check=True,timeout=20)
    assert subprocess.run([str(exe), 'chrome-extension://'+'b'*32+'/'], timeout=8).returncode == 3
    ping=b'{"ping":true}'
    child=subprocess.Popen([str(exe),origin],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    try:
        child.stdin.write(struct.pack('<I',len(ping))+ping)
        child.stdin.flush()
        import queue, threading
        frames=queue.Queue()
        def read():
            hdr=child.stdout.read(4)
            frames.put(child.stdout.read(struct.unpack('<I',hdr)[0]) if len(hdr)==4 else b'')
        threading.Thread(target=read,daemon=True).start()
        assert json.loads(frames.get(timeout=8))=={'state':'pong'}
        child.stdin.close()
        assert child.wait(timeout=8)==0
    finally:
        if child.poll() is None:
            child.kill()
            child.wait()
print('PASS: compiled native host; wrong origin rejected; ping/pong; clean shutdown')
