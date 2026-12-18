import ctypes as C
import ctypes.wintypes as W

mm=C.windll.winmm
class Fmt(C.Structure):
    _pack_=1
    _fields_=[('tag',W.WORD),('channels',W.WORD),('rate',W.DWORD),('avg',W.DWORD),('align',W.WORD),('bits',W.WORD),('extra',W.WORD)]
class Header(C.Structure):
    _fields_=[('data',C.c_void_p),('size',W.DWORD),('recorded',W.DWORD),('user',C.c_size_t),('flags',W.DWORD),('loops',W.DWORD),('next',C.c_void_p),('reserved',C.c_size_t)]
def check(rc):
    if rc: raise RuntimeError('Windows audio error '+str(rc))
class Audio:
    def __init__(self):
        self.handle=C.c_void_p(); self.queue=[]
        fmt=Fmt(1,1,24000,48000,2,16,0)
        check(mm.waveOutOpen(C.byref(self.handle),W.UINT(0xffffffff),C.byref(fmt),C.c_size_t(0),C.c_size_t(0),W.DWORD(0)))
    def push(self,data):
        buf=C.create_string_buffer(data)
        hdr=Header(C.addressof(buf),len(data),0,0,0,0,None,0)
        check(mm.waveOutPrepareHeader(self.handle,C.byref(hdr),C.sizeof(hdr)))
        self.queue.append((hdr,buf))
        check(mm.waveOutWrite(self.handle,C.byref(hdr),C.sizeof(hdr)))
    def pump(self):
        while self.queue and self.queue[0][0].flags&1:
            h,_=self.queue.pop(0); mm.waveOutUnprepareHeader(self.handle,C.byref(h),C.sizeof(h))
    def close(self):
        mm.waveOutReset(self.handle);self.pump();mm.waveOutClose(self.handle)
