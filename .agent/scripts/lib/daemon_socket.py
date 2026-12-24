"""Where the orchestrator daemon listens: one answer for the daemon and all its clients."""
import errno
import hashlib
import socket
import uuid
from pathlib import Path

NAME = "orchestrator.sock"
_NO_SOCKETS_HERE = {errno.EOPNOTSUPP, errno.ENOTSUP, errno.EPERM, errno.EACCES, errno.EROFS}


def daemon_socket_path(repo_root: Path) -> Path:
    """`.agent/bus/orchestrator.sock`, or a path in the home directory if that place cannot hold a socket.

    A Windows drive seen from WSL (`/mnt/d`) has no Unix sockets, and a socket path is limited to about
    108 bytes. The second path depends only on the repository, so every process finds the same one,
    also when the caller spelled the case-insensitive Windows path in another case.
    """
    in_repo = repo_root / ".agent" / "bus" / NAME
    if in_repo.is_socket() or _can_hold_socket(in_repo.parent):
        return in_repo
    key = hashlib.sha256(str(repo_root.resolve()).casefold().encode()).hexdigest()[:12]
    return Path.home() / ".cache" / "agent-kit" / f"{key}.sock"


def _can_hold_socket(folder: Path) -> bool:
    if not hasattr(socket, "AF_UNIX"):
        return True  # Windows Python: there is no better place either
    probe = folder / uuid.uuid4().hex[:len(NAME)]  # as long as the real name, for the limit on the length
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.bind(str(probe))
        return True
    except OSError as e:
        # "AF_UNIX path too long" has no errno. Another error, such as a full disk, says nothing about the place.
        return e.errno is not None and e.errno not in _NO_SOCKETS_HERE
    finally:
        try:
            probe.unlink(missing_ok=True)
        except OSError:
            pass  # an empty leftover in the gitignored bus folder
