"""Proof that nothing goes online.

install() blocks every outgoing connection made by Python code in this process (only this
computer, 127.0.0.1 / ::1 / local sockets, is allowed) and records each attempt.
os_check() asks macOS itself (lsof) which internet sockets this process has open right now,
which also covers native code the Python guard cannot see.
"""
from __future__ import annotations

import os
import socket
import subprocess

attempts: list[str] = []
_LOCAL = {"127.0.0.1", "::1", "localhost", "0.0.0.0", ""}
_orig = {}


class NetworkBlocked(OSError):
    pass


def _is_local(address) -> bool:
    if isinstance(address, (str, bytes)):  # AF_UNIX path
        return True
    return isinstance(address, tuple) and str(address[0]) in _LOCAL


def _block(what):
    attempts.append(what)
    raise NetworkBlocked(f"Redact for AI works offline: blocked a connection to {what}")


def install():
    if _orig:
        return
    _orig.update(connect=socket.socket.connect, connect_ex=socket.socket.connect_ex,
                 sendto=socket.socket.sendto, getaddrinfo=socket.getaddrinfo)

    def connect(self, address):
        if not _is_local(address):
            _block(repr(address))
        return _orig["connect"](self, address)

    def connect_ex(self, address):
        if not _is_local(address):
            _block(repr(address))
        return _orig["connect_ex"](self, address)

    def sendto(self, data, *args):
        if not _is_local(args[-1]):
            _block(repr(args[-1]))
        return _orig["sendto"](self, data, *args)

    def getaddrinfo(host, *args, **kw):
        if host is not None and str(host) not in _LOCAL:
            _block(str(host))
        return _orig["getaddrinfo"](host, *args, **kw)

    socket.socket.connect, socket.socket.connect_ex, socket.socket.sendto = connect, connect_ex, sendto
    socket.getaddrinfo = getaddrinfo


def uninstall():
    if not _orig:
        return
    socket.socket.connect, socket.socket.connect_ex = _orig["connect"], _orig["connect_ex"]
    socket.socket.sendto, socket.getaddrinfo = _orig["sendto"], _orig["getaddrinfo"]
    _orig.clear()


def os_check() -> list[str]:
    """Internet sockets this process holds, as macOS reports them (empty list = none)."""
    r = subprocess.run(["lsof", "-nP", "-a", "-i", "-p", str(os.getpid())], capture_output=True, text=True)
    return [line for line in r.stdout.splitlines()[1:] if line.strip()]
