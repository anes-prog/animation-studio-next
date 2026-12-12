"""Windows x64 process containment using documented Win32 Job Objects.

A trusted Python gate waits for one byte before it starts the actual command.
Assign the gate to a non-inheritable kill-on-close Job before releasing it.
No shell, no breakaway, no process-wide elevation.
"""
import ctypes as C
from ctypes import wintypes as W
import os
import subprocess
import sys
from .locks import StoreError,require

SIZE=C.c_size_t
class Basic(C.Structure):
    _fields_=[("PerProcessUserTimeLimit",C.c_longlong),("PerJobUserTimeLimit",C.c_longlong),
      ("LimitFlags",W.DWORD),("MinimumWorkingSetSize",SIZE),("MaximumWorkingSetSize",SIZE),
      ("ActiveProcessLimit",W.DWORD),("Affinity",SIZE),("PriorityClass",W.DWORD),("SchedulingClass",W.DWORD)]
class IO(C.Structure):
    _fields_=[(n,C.c_ulonglong) for n in ("ReadOperationCount","WriteOperationCount","OtherOperationCount",
                                         "ReadTransferCount","WriteTransferCount","OtherTransferCount")]
class Extended(C.Structure):
    _fields_=[("BasicLimitInformation",Basic),("IoInfo",IO),("ProcessMemoryLimit",SIZE),
              ("JobMemoryLimit",SIZE),("PeakProcessMemoryUsed",SIZE),("PeakJobMemoryUsed",SIZE)]
class Memory(C.Structure):
    _fields_=[("dwLength",W.DWORD),("dwMemoryLoad",W.DWORD)]+[(n,C.c_ulonglong) for n in
        ("ullTotalPhys","ullAvailPhys","ullTotalPageFile","ullAvailPageFile","ullTotalVirtual","ullAvailVirtual","ullAvailExtendedVirtual")]
class Counters(C.Structure):
    _fields_=[("cb",W.DWORD),("PageFaultCount",W.DWORD)]+[(n,SIZE) for n in
        ("PeakWorkingSetSize","WorkingSetSize","QuotaPeakPagedPoolUsage","QuotaPagedPoolUsage",
         "QuotaPeakNonPagedPoolUsage","QuotaNonPagedPoolUsage","PagefileUsage","PeakPagefileUsage")]
class Pids(C.Structure):
    _fields_=[("assigned",W.DWORD),("count",W.DWORD),("ids",SIZE*256)]

def api():
    require(os.name=="nt","WINDOWS_ONLY",3)
    k=C.WinDLL("kernel32",use_last_error=True)
    specs={"CreateJobObjectW":([C.c_void_p,W.LPCWSTR],W.HANDLE),
      "SetInformationJobObject":([W.HANDLE,C.c_int,C.c_void_p,W.DWORD],W.BOOL),
      "QueryInformationJobObject":([W.HANDLE,C.c_int,C.c_void_p,W.DWORD,C.c_void_p],W.BOOL),
      "AssignProcessToJobObject":([W.HANDLE,W.HANDLE],W.BOOL),
      "TerminateJobObject":([W.HANDLE,W.UINT],W.BOOL),
      "OpenProcess":([W.DWORD,W.BOOL,W.DWORD],W.HANDLE),
      "CloseHandle":([W.HANDLE],W.BOOL),
      "GetCurrentProcess":([],W.HANDLE),
      "GetProcessAffinityMask":([W.HANDLE,C.POINTER(SIZE),C.POINTER(SIZE)],W.BOOL),
      "GlobalMemoryStatusEx":([C.POINTER(Memory)],W.BOOL),
      "GetExitCodeProcess":([W.HANDLE,C.POINTER(W.DWORD)],W.BOOL)}
    for name,(args,result) in specs.items():
        f=getattr(k,name);f.argtypes=args;f.restype=result
    return k

def checked(ok,reason):
    if not ok: raise StoreError(4,reason+"_WIN32_"+str(C.get_last_error()))

def affinity(k):
    current=SIZE();system=SIZE()
    checked(k.GetProcessAffinityMask(k.GetCurrentProcess(),C.byref(current),C.byref(system)),"AFFINITY_QUERY_FAILED")
    return current.value

def capacity():
    try:
        k=api()
        m=Memory();m.dwLength=C.sizeof(m)
        checked(k.GlobalMemoryStatusEx(C.byref(m)),"MEMORY_QUERY_FAILED")
        return float(affinity(k).bit_count()),int(m.ullAvailPhys)
    except (OSError,StoreError):
        return None,None

GATE="import sys,subprocess; assert sys.stdin.buffer.read(1)==b'G'; sys.exit(subprocess.call(sys.argv[1:],stdin=subprocess.DEVNULL))"

class WindowsJob:
    def __init__(self,argv,*,cwd,env,memory_bytes,threads):
        self.k=api()
        self.handle=self.k.CreateJobObjectW(None,None)
        checked(self.handle,"JOB_CREATE_FAILED")
        self.proc=None
        try:
            mask=affinity(self.k)
            selected=0
            for _ in range(threads):
                bit=mask&-mask
                selected|=bit;mask^=bit
            require(selected.bit_count()==threads,"JOB_CPU_INSUFFICIENT",5)
            limits=Extended()
            # KILL_ON_JOB_CLOSE | JOB_MEMORY | AFFINITY
            limits.BasicLimitInformation.LimitFlags=0x2000|0x200|0x10
            limits.BasicLimitInformation.Affinity=selected
            limits.JobMemoryLimit=memory_bytes
            checked(self.k.SetInformationJobObject(self.handle,9,C.byref(limits),C.sizeof(limits)),"JOB_LIMIT_FAILED")
            self.proc=subprocess.Popen([sys._base_executable,"-I","-c",GATE,*map(str,argv)],cwd=cwd,env=env,
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
            process=self.k.OpenProcess(0x100|0x1|0x400,False,self.proc.pid)
            checked(process,"JOB_OPEN_PROCESS_FAILED")
            try:
                checked(self.k.AssignProcessToJobObject(self.handle,process),"JOB_ASSIGN_FAILED")
            finally:self.k.CloseHandle(process)
            self.proc.stdin.write(b"G");self.proc.stdin.flush();self.proc.stdin.close()
        except BaseException:
            if self.proc is not None:
                self.proc.kill();self.proc.wait(timeout=5)
                if self.proc.stdout:self.proc.stdout.close()
                if self.proc.stdin and not self.proc.stdin.closed:self.proc.stdin.close()
            self.close()
            raise

    def rss(self):
        p=Pids()
        checked(self.k.QueryInformationJobObject(self.handle,3,C.byref(p),C.sizeof(p),None),"JOB_PID_QUERY_FAILED")
        require(p.count<=256 and p.assigned==p.count,"JOB_PROCESS_LIST_INCOMPLETE",5)
        ps=C.WinDLL("psapi",use_last_error=True)
        fn=ps.GetProcessMemoryInfo
        fn.argtypes=[W.HANDLE,C.POINTER(Counters),W.DWORD];fn.restype=W.BOOL
        total=0
        for pid in p.ids[:p.count]:
            h=self.k.OpenProcess(0x400|0x10,False,pid)
            if not h:
                if C.get_last_error()==87:continue # exited between snapshot and open
                checked(h,"JOB_RSS_OPEN_FAILED")
            try:
                m=Counters();m.cb=C.sizeof(m)
                if not fn(h,C.byref(m),C.sizeof(m)):
                    code=W.DWORD()
                    if self.k.GetExitCodeProcess(h,C.byref(code)) and code.value!=259:continue
                    checked(False,"JOB_RSS_QUERY_FAILED")
                total+=m.WorkingSetSize
            finally:self.k.CloseHandle(h)
        return total

    def close(self):
        if self.handle:
            h=self.handle;self.handle=None
            # Terminate all descendants even if the gate exited; close is fallback.
            self.k.TerminateJobObject(h,1)
            checked(self.k.CloseHandle(h),"JOB_CLOSE_FAILED")
