import socket

import pytest

from redactforai import offline
from redactforai.restore import build_key, restore


def test_key_restores_fullest_form_and_tolerates_ai_edits():
    text = "Mario Rossi e ROSSI"
    key = build_key(text, [(0, 11, "PERSON", "Persona_1"), (14, 19, "PERSON", "Persona_1")])
    assert key["Persona_1"]["forms"] == ["Mario Rossi", "ROSSI"]
    out, n = restore("Persona_1 ha ragione. persona_1, Persona 1 e Persona\\_1. Persona_12 resta.", key)
    assert out == "Mario Rossi ha ragione. Mario Rossi, Mario Rossi e Mario Rossi. Persona_12 resta."
    assert n == 4


def test_guard_blocks_internet_and_counts():
    offline.install()
    try:
        before = len(offline.attempts)
        with pytest.raises(OSError):
            socket.create_connection(("example.com", 443), timeout=1)
        s = socket.socket()
        with pytest.raises(OSError):
            s.connect(("93.184.216.34", 80))
        s.close()
        assert len(offline.attempts) == before + 2
        # this computer stays reachable (a refused local port is fine, it is not blocked)
        s = socket.socket()
        s.connect_ex(("127.0.0.1", 9))  # no exception: local is allowed
        s.close()
        assert len(offline.attempts) == before + 2
    finally:
        offline.uninstall()


def test_os_check_runs():
    assert isinstance(offline.os_check(), list)
