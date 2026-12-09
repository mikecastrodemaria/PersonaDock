"""Tests for the public (cloud) deployment: isolation and outbound URL guard."""

import socket
import pytest

from core.database import Database
from core.settings import SettingsManager
from core.url_guard import validate_public_url
from conversation.manager import ConversationManager


def _fake_dns(monkeypatch, ip):
    monkeypatch.setattr(socket, "getaddrinfo",
                        lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443))])


@pytest.mark.parametrize("url", [
    "http://example.com", "ftp://example.com", "https://", "not a url",
    "https://user:pw@example.com",
])
def test_url_guard_rejects_bad_shapes(url):
    assert validate_public_url(url)[0] is False


@pytest.mark.parametrize("ip", ["127.0.0.1", "10.0.0.5", "192.168.1.10", "169.254.169.254", "172.16.0.1"])
def test_url_guard_rejects_internal_addresses(monkeypatch, ip):
    _fake_dns(monkeypatch, ip)
    ok, reason = validate_public_url("https://tunnel.example.com")
    assert ok is False and reason


def test_url_guard_accepts_public_https(monkeypatch):
    _fake_dns(monkeypatch, "93.184.216.34")
    assert validate_public_url("https://tunnel.example.com:8443/") == (True, "")


def test_in_memory_databases_are_isolated():
    def session():
        db = Database(None); db.connect()
        db.execute("INSERT INTO personas (id, name, file_path) VALUES ('p', 'P', 'x')"); db.commit()
        return db, ConversationManager(db)
    (db_a, a), (db_b, b) = session(), session()
    conv = a.create_conversation("p", "demo")
    a.add_message(conv.id, "user", "secret du visiteur A")
    assert len(a.list_conversations("p")) == 1 and b.list_conversations("p") == []
    assert b.search_conversations("secret") == []
    assert db_a.get_stats()["size_bytes"] == 0


def test_in_memory_settings_never_touch_disk(tmp_path):
    s1, s2 = SettingsManager(None), SettingsManager(None)
    s1.set("ollama_base_url", "https://a.example"); s1.save()
    assert s2.get("ollama_base_url") is None
    assert list(tmp_path.iterdir()) == []
