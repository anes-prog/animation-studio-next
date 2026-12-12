"""Persistent per-job OS lock. Never unlink a lock file."""
import os
from pathlib import Path
import stat


class StoreError(RuntimeError):
    def __init__(self, code, reason):
        self.code = code
        self.reason = reason
        super().__init__(reason)


def require(condition, reason, code=7):
    if not condition:
        raise StoreError(code, reason)


def plain(path, directory=False):
    """Reject symlinks/reparse points in owned paths; no hostile-writer guarantee."""
    path = Path(path)
    s = path.lstat()
    require(not stat.S_ISLNK(s.st_mode) and not (getattr(s, "st_file_attributes", 0) & 0x400),
            "UNSAFE_OWNED_PATH")
    require(stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode),
            "INVALID_OWNED_PATH")
    return s


class JobLock:
    def __init__(self, path):
        self.path = Path(path)
        self.fd = None

    def __enter__(self):
        require(self.fd is None, "LOCK_ALREADY_HELD", 8)
        if self.path.exists() or self.path.is_symlink():
            plain(self.path)
        fd = os.open(self.path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
        try:
            require(stat.S_ISREG(os.fstat(fd).st_mode), "INVALID_LOCK")
            if os.name == "nt":
                import msvcrt
                # Keep the same persistent byte region across every lock holder.
                if os.fstat(fd).st_size == 0:
                    os.write(fd, b"\0")
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            elif os.name == "posix":
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            else:
                raise StoreError(3, "LOCK_PLATFORM_UNSUPPORTED")
        except OSError as exc:
            os.close(fd)
            raise StoreError(8, "JOB_LOCK_BUSY_OR_UNAVAILABLE") from exc
        except BaseException:
            os.close(fd)
            raise
        self.fd = fd
        return self

    def __exit__(self, *_):
        # Closing releases the OS lock even after process termination.
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
