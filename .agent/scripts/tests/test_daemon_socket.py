#!/usr/bin/env python3
"""The daemon and its clients agree on a socket path that works."""
import errno
import socket

import pytest

from lib import daemon_socket


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(daemon_socket.Path, "home", lambda: tmp_path / "home")
    return tmp_path / "home"


def failing_bind(monkeypatch, error):
    class Socket(socket.socket):
        def bind(self, _):
            raise error

    monkeypatch.setattr(daemon_socket.socket, "socket", Socket)


def test_stays_in_the_repository_and_leaves_no_probe(tmp_path, home):
    path = daemon_socket.daemon_socket_path(tmp_path)

    assert path == tmp_path / ".agent" / "bus" / "orchestrator.sock"
    assert list(path.parent.iterdir()) == []


def test_moves_home_when_the_disk_has_no_sockets(tmp_path, home, monkeypatch):
    failing_bind(monkeypatch, OSError(errno.EOPNOTSUPP, "Operation not supported"))

    path = daemon_socket.daemon_socket_path(tmp_path)

    assert path.parent == home / ".cache" / "agent-kit"
    assert path == daemon_socket.daemon_socket_path(tmp_path) != daemon_socket.daemon_socket_path(tmp_path / "other")

    assert path == daemon_socket.daemon_socket_path(tmp_path.parent / tmp_path.name.upper())


def test_moves_home_when_the_path_is_too_long(tmp_path, home):
    assert daemon_socket.daemon_socket_path(tmp_path / ("x" * 120)).parent == home / ".cache" / "agent-kit"


def test_a_passing_error_does_not_move_the_socket(tmp_path, home, monkeypatch):
    failing_bind(monkeypatch, OSError(errno.ENOSPC, "No space left on device"))

    assert daemon_socket.daemon_socket_path(tmp_path).name == "orchestrator.sock"
