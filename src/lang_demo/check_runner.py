"""Run the sample-app tests in a read-only, offline Linux subprocess."""

import ctypes
import errno
import os
import platform
import resource
import sys
from pathlib import Path


def confine(workspace: Path, executable: Path):
    if sys.platform != "linux" or platform.machine() not in {"x86_64", "aarch64"}:
        raise RuntimeError("Application checks require Linux x86-64 or ARM64 with Landlock and libseccomp.")

    libc = ctypes.CDLL(None, use_errno=True)
    create_ruleset, add_rule, restrict_self = 444, 445, 446
    if libc.syscall(create_ruleset, None, 0, 1) < 3:
        raise RuntimeError("Application checks require Linux Landlock ABI 3 or newer.")

    # Restrict filesystem access through TRUNCATE (ABI 3), allowing only reads
    # and execution from the interpreter's runtime and this working copy.
    handled = ctypes.c_uint64((1 << 15) - 1)
    ruleset = libc.syscall(create_ruleset, ctypes.byref(handled), ctypes.sizeof(handled), 0)

    class PathRule(ctypes.Structure):
        _fields_ = [("access", ctypes.c_uint64), ("parent_fd", ctypes.c_int32)]

    def checked(result):
        if result < 0:
            raise OSError(ctypes.get_errno(), "Could not isolate the application test process")

    checked(ruleset)
    try:
        runtime_paths = {Path(sys.base_prefix) / "lib", Path("/lib"), Path("/lib64"), Path("/etc/ld.so.cache")}
        for path in {workspace, executable} | runtime_paths:
            if not path.exists():
                continue
            fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                access = 0b101 if path == executable else 0b100
                if path.is_dir():
                    access |= 0b1000
                    if path != workspace:
                        access |= 0b1
                rule = PathRule(access, fd)
                checked(libc.syscall(add_rule, ruleset, 1, ctypes.byref(rule), 0))
            finally:
                os.close(fd)
        checked(libc.prctl(38, 1, 0, 0, 0))  # PR_SET_NO_NEW_PRIVS
        checked(libc.syscall(restrict_self, ruleset, 0))
    finally:
        os.close(ruleset)


def restrict_syscalls():
    seccomp = ctypes.CDLL("libseccomp.so.2")
    seccomp.seccomp_init.argtypes = [ctypes.c_uint32]
    seccomp.seccomp_init.restype = ctypes.c_void_p
    seccomp.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    seccomp.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    seccomp.seccomp_load.argtypes = [ctypes.c_void_p]
    seccomp.seccomp_release.argtypes = [ctypes.c_void_p]
    context = seccomp.seccomp_init(0x00050000 | errno.EPERM)  # SCMP_ACT_ERRNO(EPERM)
    if not context:
        raise RuntimeError("Could not initialize the application test syscall filter.")
    allowed = """
        access arch_prctl brk clock_getres clock_gettime close execve exit exit_group
        faccessat faccessat2 fcntl fstat futex futex_time64 getcwd getdents64 getegid geteuid
        getgid getpid getrandom gettid getuid ioctl landlock_add_rule landlock_create_ruleset
        landlock_restrict_self lseek madvise mmap mprotect mremap munmap newfstatat openat
        prctl pread64 read readlink readlinkat readv rseq rt_sigaction rt_sigprocmask rt_sigreturn
        set_robust_list set_tid_address sigaltstack stat statx sysinfo uname write writev
    """
    try:
        for name in allowed.split():
            number = seccomp.seccomp_syscall_resolve_name(name.encode())
            if number >= 0 and seccomp.seccomp_rule_add(context, 0x7FFF0000, number, 0):  # SCMP_ACT_ALLOW
                raise RuntimeError("Could not configure the application test syscall filter.")
        if seccomp.seccomp_load(context):
            raise RuntimeError("Could not activate the application test syscall filter.")
    finally:
        seccomp.seccomp_release(context)


def main():
    workspace, directory = map(Path, sys.argv[1:])
    executable = Path(sys.executable).resolve()
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (15, 15))
        resource.setrlimit(resource.RLIMIT_FSIZE, (131_072, 131_072))
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
        restrict_syscalls()
        confine(workspace, executable)
        os.execv(executable, [str(executable), "-I", "-B", "-S", "-m", "unittest", "discover", "-s", str(directory), "-v"])
    except (OSError, RuntimeError) as error:
        print(f"Application check isolation unavailable: {error}", file=sys.stderr)
        raise SystemExit(125) from error


if __name__ == "__main__":
    main()
