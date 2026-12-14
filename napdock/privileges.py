"""Start as root just long enough to join the Docker socket's group, then drop to the napdock user.

Why: the group that owns /var/run/docker.sock differs from machine to machine (126, 988, 999, 0 on
Docker Desktop ...). Asking the person to configure it (``DOCKER_GID``) breaks as soon as it is
forgotten. Instead the container reads the socket's group itself, so nothing needs to be configured.

The process keeps only CAP_SETUID/CAP_SETGID until the switch (see docker-compose.yml); after
``setuid`` to a non-root user it holds no capabilities at all and cannot become root again.
"""
from __future__ import annotations

import logging
import os

log = logging.getLogger(__name__)

SOCKET_PATH = "/var/run/docker.sock"
RUN_AS_UID = 10001
RUN_AS_GID = 10001


def drop_privileges(
    socket_path: str = SOCKET_PATH, uid: int = RUN_AS_UID, gid: int = RUN_AS_GID
) -> bool:
    """When running as root: join the socket's group and become ``uid:gid``. Returns True if it switched.

    When already non-root (for example the image run with ``--user`` and ``--group-add``) nothing
    changes, so the old way of configuring the group keeps working.
    """
    if os.geteuid() != 0:
        return False
    groups: list[int] = []
    try:
        groups.append(os.stat(socket_path).st_gid)
    except OSError as exc:  # no socket mounted: the UI will report it, the app must still start
        log.warning("cannot stat the Docker socket, starting without access to it",
                    extra={"path": socket_path, "error": str(exc)})
    try:
        os.setgroups(groups)   # replaces root's groups: from here on only the socket's group
        os.setgid(gid)
        os.setuid(uid)         # last: afterwards setgroups/setgid are no longer allowed
    except PermissionError as exc:
        raise RuntimeError(
            "cannot switch from root to the napdock user: the container needs the SETUID and SETGID "
            "capabilities (cap_add in docker-compose.yml, or --cap-add SETUID --cap-add SETGID)"
        ) from exc
    if os.geteuid() == 0 or os.getegid() == 0:  # pragma: no cover - defensive
        raise RuntimeError("failed to drop root privileges")
    return True
