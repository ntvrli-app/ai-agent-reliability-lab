"""Run a reviewed Python checker against a disposable fixture on Debian Linux.

Live scoring only. Missing isolation features are fatal. Never retry on the host.
"""

from __future__ import annotations

import ctypes
import errno
from functools import cache
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

# Allow ordinary file reads, Python startup and output. All unlisted calls,
# including sockets, io_uring, process creation and namespace changes, fail.
_ALLOWED = b"""
    read write readv writev pread64 close lseek openat getdents64
    stat fstat lstat newfstatat statx access faccessat faccessat2 readlink readlinkat
    getcwd fcntl ioctl dup dup2 dup3
    brk mmap mprotect munmap mremap madvise arch_prctl set_tid_address
    set_robust_list rseq futex
    rt_sigaction rt_sigprocmask rt_sigreturn sigaltstack
    getpid getppid gettid getuid geteuid getgid getegid getgroups
    clock_gettime clock_nanosleep gettimeofday getrandom getrusage times
    sched_getaffinity uname sysinfo prlimit64
    execve wait4 waitid exit exit_group
""".split()
_OUTPUT_LIMIT = 64 * 1024


def _filter(fd: int) -> None:
    """Write a native-architecture BPF filter for bubblewrap."""
    lib = ctypes.CDLL("libseccomp.so.2")
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_rule_add.argtypes = [
        ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint,
    ]
    lib.seccomp_export_bpf.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    lib.seccomp_release.restype = None

    ctx = lib.seccomp_init(0x00050000 | errno.EPERM)  # SCMP_ACT_ERRNO
    if not ctx:
        raise RuntimeError("Cannot initialize seccomp")
    try:
        for name in _ALLOWED:
            nr = lib.seccomp_syscall_resolve_name(name)
            if nr == -1 or lib.seccomp_rule_add(ctx, 0x7FFF0000, nr, 0):  # ALLOW
                raise RuntimeError(f"Cannot allow syscall {name!r}")
        if lib.seccomp_export_bpf(ctx, fd):
            raise RuntimeError("Cannot export seccomp filter")
    finally:
        lib.seccomp_release(ctx)
    os.lseek(fd, 0, os.SEEK_SET)


@cache
def _runtime() -> list[str]:
    # Inspect only the trusted system interpreter and its standard extensions.
    python = Path("/usr/bin/python3")
    stdlib = Path("/usr/lib") / python.resolve(strict=True).name
    extensions = sorted((stdlib / "lib-dynload").glob("*.so"))
    deps = subprocess.check_output(
        ["/usr/bin/ldd", python, *extensions], env={}, text=True, timeout=5,
    )
    libs = sorted(set(re.findall(r"^\s*(?:\S+ => )?(/\S+) \(", deps, re.M)))
    return [arg for p in [str(python), str(stdlib), *libs] for arg in ("--ro-bind", p, p)]


def run(script: Path, site: Path, args: list[str]) -> subprocess.CompletedProcess[bytes]:
    """Return bytes on both streams. Timeout raises subprocess.TimeoutExpired."""
    if sys.platform != "linux":
        raise RuntimeError("Live scoring requires Linux isolation")
    if site.name in {"", ".", "..", "checker.py"} or site.is_symlink() or not site.is_dir():
        raise ValueError("Expected a named disposable site directory")
    if script.is_symlink() or not script.is_file():
        raise ValueError("Expected a regular checker file")

    mapped = f"/work/{site.name}"
    with (
        tempfile.TemporaryFile() as policy,
        tempfile.TemporaryFile() as out,
        tempfile.TemporaryFile() as err,
    ):
        fd = policy.fileno()
        _filter(fd)
        command = [
            "/usr/bin/prlimit", "--as=268435456", "--cpu=3", "--nofile=64",
            "--core=0", f"--fsize={_OUTPUT_LIMIT + 1}", "--",
            "/usr/bin/bwrap", "--unshare-user", "--unshare-pid", "--unshare-ipc",
            "--unshare-uts", "--hostname", "checker", "--disable-userns",
            "--cap-drop", "ALL", "--die-with-parent", "--new-session", "--clearenv",
            *_runtime(),
            "--ro-bind", str(script.absolute()), "/work/checker.py",
            "--ro-bind", str(site.absolute()), mapped,
            "--chdir", "/work", "--remount-ro", "/", "--seccomp", str(fd),
            "--", "/usr/bin/python3", "-I", "-B", "/work/checker.py", mapped, *args,
        ]
        result = subprocess.run(
            command, env={}, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
            pass_fds=(fd,), timeout=5,
        )
        # Reserve one byte to detect truncation even on an apparent success.
        if any(os.fstat(f.fileno()).st_size > _OUTPUT_LIMIT for f in (out, err)):
            return subprocess.CompletedProcess(command, 1, b"", b"Output limit exceeded\n")
        out.seek(0)
        err.seek(0)
        result.stdout = out.read(_OUTPUT_LIMIT)
        result.stderr = err.read(_OUTPUT_LIMIT)
        return result
