"""Joining the Docker socket's group by itself, then dropping root (napdock/privileges.py)."""
import os
import subprocess
import sys
import textwrap

import pytest

from napdock import privileges

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_not_root_changes_nothing(monkeypatch):
    monkeypatch.setattr(os, "geteuid", lambda: 1000)
    called = []
    monkeypatch.setattr(os, "setuid", lambda *_: called.append("setuid"))
    assert privileges.drop_privileges("/nonexistent") is False
    assert called == []


def _run_as_root(body: str) -> subprocess.CompletedProcess:
    code = "import os, sys\nsys.path.insert(0, %r)\nfrom napdock.privileges import drop_privileges\n" % ROOT
    return subprocess.run([sys.executable, "-I", "-c", code + textwrap.dedent(body)],
                          capture_output=True, text=True, timeout=30)


needs_root = pytest.mark.skipif(os.geteuid() != 0, reason="needs root to change uid/gid")


@needs_root
def test_joins_the_sockets_group_then_drops_root(tmp_path):
    sock = tmp_path / "docker.sock"
    sock.write_text("")
    os.chown(sock, 0, 4242)               # the group differs on every machine: 126, 988, 999 ...
    out = _run_as_root(f"""
        assert drop_privileges({str(sock)!r}, uid=10001, gid=10001) is True
        print(os.getuid(), os.getgid(), sorted(os.getgroups()))
        try:
            os.setuid(0)
            print("REGAINED")
        except PermissionError:
            print("cannot regain root")
    """)
    assert out.returncode == 0, out.stderr
    assert out.stdout.split("\n")[0] == "10001 10001 [4242]"
    assert "cannot regain root" in out.stdout and "REGAINED" not in out.stdout


@needs_root
def test_missing_socket_still_drops_root(tmp_path):
    out = _run_as_root(f"""
        assert drop_privileges({str(tmp_path / 'nothing')!r}, uid=10001, gid=10001) is True
        print(os.getuid(), os.getgid(), os.getgroups())
    """)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "10001 10001 []"
