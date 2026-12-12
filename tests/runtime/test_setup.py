"""N03.01 setup policy and cache ownership regression, no installs in unit tests."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

from animation_studio.runtime.profiles import profile_for,read_profile,system_inventory,CORE
from animation_studio.runtime.cache import owned_root,owned_dir,clear_owned_cache,bytes_used
from animation_studio.runtime.setup import command,setup
from animation_studio.runtime.locks import StoreError
import time

ROOT=Path(__file__).resolve().parents[2]

class SetupTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)

    def test_profile_exact_lock_and_core_versions(self):
        v=read_profile(ROOT/"profiles/math-2d",profile_for("math-2d"))
        self.assertEqual(v["manim"],"0.22.1")
        for n,version in CORE.items(): self.assertEqual(v[n],version)
        self.assertEqual(v["animation-studio-next"],"0.1.0")

    def test_unknown_profiles_fail(self):
        for name in ("voice","3d","../math-2d"):
            with self.assertRaises(StoreError) as e: profile_for(name)
            self.assertEqual(e.exception.reason,"PROFILE_NOT_QUALIFIED")

    def test_tampered_lock_and_project(self):
        dest=self.root/"profile"
        shutil.copytree(ROOT/"profiles/math-2d",dest,ignore=shutil.ignore_patterns(".venv"))
        lock=dest/"uv.lock"
        original=lock.read_bytes()
        lock.write_bytes(original+b"\n")
        with self.assertRaises(StoreError) as e:read_profile(dest,profile_for("math-2d"))
        self.assertEqual(e.exception.reason,"LOCK_MISSING_OR_MISMATCH")
        lock.write_bytes(original)
        project=dest/"pyproject.toml"
        project.write_bytes(project.read_bytes()+b"\n")
        with self.assertRaises(StoreError) as e:read_profile(dest,profile_for("math-2d"))
        self.assertEqual(e.exception.reason,"PROFILE_PROJECT_MISMATCH")

    def test_missing_system_dependency_actionable(self):
        with patch("animation_studio.runtime.profiles.platform.system",return_value="Linux"),patch("animation_studio.runtime.profiles.platform.machine",return_value="x86_64"),patch("animation_studio.runtime.profiles.sys.version_info",(3,12)),patch("animation_studio.runtime.profiles.linux_capacity",return_value=(4,8*1024**3)),patch("animation_studio.runtime.profiles.shutil.disk_usage",return_value=shutil._ntuple_diskusage(20*1024**3,0,20*1024**3)),patch("animation_studio.runtime.profiles.shutil.which",return_value=None):
            with self.assertRaises(StoreError) as e:system_inventory(profile_for("math-2d"),self.root)
            self.assertEqual(e.exception.reason,"SYSTEM_MISSING_FFMPEG")

    def test_unowned_directory_never_deleted(self):
        user=self.root/"personal"
        user.mkdir()
        (user/"file.txt").write_text("keep")
        with self.assertRaises(StoreError):owned_root(user)
        with self.assertRaises(StoreError):clear_owned_cache(user)
        self.assertEqual((user/"file.txt").read_text(),"keep")

    def test_owned_cache_cleanup_preserves_environment(self):
        root=owned_root(self.root/"owned")
        cache=owned_dir(root,"cache")
        (cache/"download").write_bytes(b"cached")
        env=owned_dir(root,"env-primary")
        (env/"receipt").write_bytes(b"keep")
        self.assertEqual(bytes_used(cache),6)
        if shutil.rmtree.avoids_symlink_attacks:
            self.assertTrue(clear_owned_cache(root)["environments_preserved"])
            self.assertFalse(cache.exists())
        else:
            with self.assertRaises(StoreError) as e:clear_owned_cache(root)
            self.assertEqual(e.exception.reason,"CACHE_DELETE_UNSUPPORTED")
            self.assertTrue(cache.exists())
        self.assertEqual((env/"receipt").read_bytes(),b"keep")

    def test_cache_symlink_rejected(self):
        root=owned_root(self.root/"owned")
        outside=self.root/"outside"
        outside.mkdir()
        (outside/"keep").write_text("keep")
        try:(root/"cache").symlink_to(outside,target_is_directory=True)
        except OSError:self.skipTest("symlink unavailable")
        with self.assertRaises(StoreError):clear_owned_cache(root)
        self.assertTrue((outside/"keep").exists())

    def test_offline_slot_guard(self):
        with self.assertRaises(StoreError) as e:
            setup(profile_id="math-2d",profile_dir=None,root_path=None,uv_path=None,wheel_path=None,slot="offline-test")
        self.assertEqual(e.exception.reason,"OFFLINE_TEST_REQUIRES_OFFLINE")

    @unittest.skipUnless(sys.platform=="linux","POSIX subprocess")
    def test_real_setup_command_timeout_and_clean_env(self):
        with self.assertRaises(StoreError) as e:
            command([sys.executable,"-I","-c","import time;time.sleep(20)"],{"PATH":"/usr/bin:/bin"},
                    self.root,time.monotonic()+.3,1000000)
        self.assertEqual(e.exception.reason,"SETUP_TIMEOUT")
        output=command([sys.executable,"-I","-c","import os;print('GEMINI_API_KEY' in os.environ)"],
                       {"PATH":"/usr/bin:/bin"},self.root,time.monotonic()+5,1000000)
        self.assertEqual(output,"False")
