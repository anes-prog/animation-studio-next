"""Actual platform primitives; platform-specific tests never imply other OS success."""
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from animation_studio.runtime.portability import native_profile,clean_env,python_path
from animation_studio.engines.registry import MATH_2D
from animation_studio.runtime.locks import StoreError
from animation_studio.runtime.setup import command,windows_sync_flags

class PortableTests(unittest.TestCase):
    def test_candidate_does_not_change_default_registry(self):
        p=native_profile(MATH_2D)
        self.assertEqual(p.platform,platform.system())
        self.assertEqual(p.lock_sha256,MATH_2D.lock_sha256)
        self.assertEqual(MATH_2D.platform,"Linux")
        self.assertEqual(p.status,"candidate")
    def test_windows_source_only_exception_is_exact(self):
        allowed={"srt":"3.5.3","manim":"0.22.1","pycairo":"1.29.2"}
        self.assertEqual(windows_sync_flags(allowed),["--no-build-package","manim","--no-build-package","pycairo"])
        with self.assertRaises(StoreError): windows_sync_flags({**allowed,"srt":"3.5.4"})
    def test_failed_command_reports_phase_and_bounded_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            with self.assertRaises(StoreError) as e:
                command([sys._base_executable,"-I","-c","print('x'*100000);raise SystemExit(17)"],
                        clean_env(p,p),p,time.monotonic()+10,1024**2)
            self.assertEqual(e.exception.reason,"SETUP_COMMAND_FAILED_NATIVE_IMPORT_PROBE_EXIT_17")
            self.assertEqual((p/"setup-failure.log").stat().st_size,65536)
    def test_venv_paths_and_clean_environment(self):
        with tempfile.TemporaryDirectory(prefix="studio path ") as tmp,patch.dict(os.environ,{"GEMINI_API_KEY":"synthetic_canary"}):
            p=Path(tmp)
            env=clean_env(p,p)
            self.assertNotIn("GEMINI_API_KEY",env)
            self.assertEqual(env["HOME"],tmp)
            self.assertEqual(python_path(p).name,"python.exe" if os.name=="nt" else "python")
    @unittest.skipUnless(os.name=="nt","Windows native Job Object")
    def test_actual_job_descendant_cleanup_and_affinity(self):
        import ctypes as C
        from ctypes import wintypes as W
        from animation_studio.runtime.windows_job import WindowsJob,capacity
        with tempfile.TemporaryDirectory(prefix="studio win ") as tmp:
            p=Path(tmp)
            code="import sys,subprocess,time,pathlib; c=subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)']); pathlib.Path('child.pid').write_text(str(c.pid)); time.sleep(60)"
            j=WindowsJob([sys._base_executable,"-I","-c",code],cwd=p,env=clean_env(p,p),
                         memory_bytes=2*1024**3,threads=2)
            h=None
            try:
                deadline=time.monotonic()+10
                while not (p/"child.pid").exists() and time.monotonic()<deadline:time.sleep(.1)
                pid=int((p/"child.pid").read_text())
                h=j.k.OpenProcess(0x100000|0x400,False,pid)
                self.assertTrue(h)
                self.assertGreater(j.rss(),0)
                mask=C.c_size_t();system=C.c_size_t()
                self.assertTrue(j.k.GetProcessAffinityMask(h,C.byref(mask),C.byref(system)))
                self.assertEqual(mask.value.bit_count(),2)
                self.assertGreaterEqual(capacity()[0],2)
            finally:
                j.close()
                j.proc.wait(timeout=5)
                j.proc.stdout.close()
                if h:
                    wait=j.k.WaitForSingleObject
                    wait.argtypes=[W.HANDLE,W.DWORD];wait.restype=W.DWORD
                    try:self.assertEqual(wait(h,5000),0)
                    finally:j.k.CloseHandle(h)
    @unittest.skipUnless(os.name=="nt","Windows native Job Object")
    def test_actual_windows_command_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            with self.assertRaises(StoreError) as e:
                command([sys._base_executable,"-I","-c","import time;time.sleep(30)"],
                        clean_env(p,p),p,time.monotonic()+1,1024**2)
            self.assertEqual(e.exception.reason,"SETUP_TIMEOUT")
            self.assertEqual(command([sys._base_executable,"-I","-c","print('ok')"],
                        clean_env(p,p),p,time.monotonic()+10,1024**2),"ok")
