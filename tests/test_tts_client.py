"""Tests for the external OpenAI-compatible TTS server client."""

import json
import struct
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from core.settings import SettingsManager, DEFAULT_SETTINGS
from core.tts_client import (
    ENGINE_EXTERNAL,
    ENGINE_OLLAMA,
    TTSClient,
    TTSServerError,
    audio_mime_for_path,
    detect_audio_format,
    extract_names,
    normalize_tts_url,
    parse_voice_list,
    resolve_voice,
    default_server_voice,
)
from persona.parser import PersonaParser

# Streaming-style WAV: sizes left at 0xFFFFFFFF, like Ollama and several servers
_STREAMING_WAV = (
    b"RIFF" + struct.pack("<I", 0xFFFFFFFF) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, 24000, 48000, 2, 16)
    + b"data" + struct.pack("<I", 0xFFFFFFFF) + b"\x00\x01" * 50
)


class _FakeTTSServer(BaseHTTPRequestHandler):
    routes = {}
    requests_seen = []
    speech_status = 200
    speech_body = _STREAMING_WAV
    speech_type = "audio/wav"

    def log_message(self, *args):
        pass

    def _send(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        cls = type(self)
        if self.path in cls.routes:
            self._send(200, json.dumps(cls.routes[self.path]).encode(), "application/json")
        else:
            self._send(404, b"{}", "application/json")

    def do_POST(self):
        cls = type(self)
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        cls.requests_seen.append((self.path, json.loads(body)))
        if self.path != "/v1/audio/speech":
            self._send(404, b"not found", "text/plain")
        else:
            self._send(cls.speech_status, cls.speech_body, cls.speech_type)


@pytest.fixture
def tts_server():
    handler = type("Handler", (_FakeTTSServer,), {"routes": {}, "requests_seen": []})
    server = HTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield handler, f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


# ── Pure helpers ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("raw, expected", [
    ("http://127.0.0.1:8880", "http://127.0.0.1:8880"),
    (" http://127.0.0.1:8880/ ", "http://127.0.0.1:8880"),
    ("http://127.0.0.1:8880/v1", "http://127.0.0.1:8880"),
    ("http://127.0.0.1:8880/v1/", "http://127.0.0.1:8880"),
    ("http://host/tts/v1/audio/speech", "http://host/tts"),
    ("", ""), (None, ""),
])
def test_normalize_tts_url(raw, expected):
    assert normalize_tts_url(raw) == expected


def test_parse_voice_list():
    assert parse_voice_list("ff_siwis, estelle;tom\n ff_siwis ,") == ["ff_siwis", "estelle", "tom"]
    assert parse_voice_list("") == [] and parse_voice_list(None) == []
    assert parse_voice_list(["a", " b "]) == ["a", "b"]


@pytest.mark.parametrize("payload, expected", [
    (["a", "b", "a"], ["a", "b"]),
    ({"voices": ["a", "b"]}, ["a", "b"]),
    ({"voices": [{"id": "ff_siwis", "name": "Siwis"}, {"name": "tom"}]}, ["ff_siwis", "tom"]),
    ({"object": "list", "data": [{"id": "kokoro"}, {"id": "tts-1"}]}, ["kokoro", "tts-1"]),
    ({"voices": ["x"], "uploaded_voices": []}, ["x"]),
    ({"error": "nope"}, []), ("text", []), (None, []), ([1, {}, ""], []),
])
def test_extract_names(payload, expected):
    assert extract_names(payload) == expected


def test_detect_audio_format():
    assert detect_audio_format(_STREAMING_WAV) == ("wav", "audio/wav")
    assert detect_audio_format(b"ID3\x04\x00" + b"\x00" * 20) == ("mp3", "audio/mpeg")
    assert detect_audio_format(b"\xff\xfb\x90\x00" + b"\x00" * 20) == ("mp3", "audio/mpeg")
    assert detect_audio_format(b"OggS" + b"\x00" * 20) == ("ogg", "audio/ogg")
    assert detect_audio_format(b"fLaC" + b"\x00" * 20) == ("flac", "audio/flac")
    assert detect_audio_format(b"\xff\xf1\x50\x80" + b"\x00" * 20) == ("aac", "audio/aac")
    assert detect_audio_format(b"") == ("wav", "audio/wav")
    assert audio_mime_for_path("media/c/aud_1.mp3") == "audio/mpeg"
    assert audio_mime_for_path("media/c/aud_1.wav") == "audio/wav"
    assert audio_mime_for_path("noext") == "audio/wav"


def test_resolve_voice_per_engine():
    persona_voice = {"voice": "alba", "server_voice": "ff_siwis"}
    assert resolve_voice(ENGINE_OLLAMA, "auto", persona_voice) == "alba"
    assert resolve_voice(ENGINE_EXTERNAL, "auto", persona_voice, ["x"]) == "ff_siwis"
    # Global override wins on both engines
    assert resolve_voice(ENGINE_OLLAMA, "marius", persona_voice) == "marius"
    assert resolve_voice(ENGINE_EXTERNAL, "tom", persona_voice) == "tom"
    # An Ollama voice name is never sent to an external server
    assert resolve_voice(ENGINE_EXTERNAL, "auto", {"voice": "alba"}, ["v1", "v2"]) == "v1"
    assert resolve_voice(ENGINE_EXTERNAL, None, {"voice": "alba"}, []) == ""
    assert resolve_voice(ENGINE_OLLAMA, "auto", None) == "default"


def test_default_server_voice_prefers_french():
    kokoro = ["af_alloy", "af_heart", "bm_george", "ff_siwis", "jf_alpha"]
    assert default_server_voice(kokoro) == "ff_siwis"
    assert default_server_voice(kokoro, prefer_french=False) == "af_alloy"
    assert default_server_voice(["en_US-amy", "fr_FR-siwis-medium"]) == "fr_FR-siwis-medium"
    assert default_server_voice(["alloy", "nova"]) == "alloy"  # no French voice: first one
    assert default_server_voice(["free_voice", "french_marie"]) == "french_marie"
    assert default_server_voice([]) == "" and default_server_voice(None) == ""
    # Persona without a server voice: French first, unless the exchange is in English
    assert resolve_voice(ENGINE_EXTERNAL, "auto", {}, kokoro) == "ff_siwis"
    assert resolve_voice(ENGINE_EXTERNAL, "auto", {}, kokoro, prefer_french=False) == "af_alloy"
    assert resolve_voice(ENGINE_EXTERNAL, "auto", {"server_voice": "bm_george"}, kokoro) == "bm_george"


# ── HTTP behaviour against a local fake server ─────────────────────────────

def test_text_to_speech_posts_openai_payload_and_repairs_wav(tts_server):
    handler, url = tts_server
    client = TTSClient(url + "/v1/")
    audio = client.text_to_speech(model="kokoro", text="  Bonjour  ", voice="ff_siwis")

    path, payload = handler.requests_seen[-1]
    assert path == "/v1/audio/speech"
    assert payload == {"model": "kokoro", "input": "Bonjour", "response_format": "wav", "voice": "ff_siwis"}
    # Header sizes rewritten with real lengths
    assert struct.unpack_from("<I", audio, 4)[0] == len(audio) - 8
    assert struct.unpack_from("<I", audio, 40)[0] == len(audio) - 44


def test_text_to_speech_omits_empty_voice_and_keeps_mp3(tts_server):
    handler, url = tts_server
    handler.speech_body = b"ID3\x04" + b"\x00" * 64
    handler.speech_type = "audio/mpeg"
    audio = TTSClient(url).text_to_speech(model="tts-1", text="Salut", voice="", speed=1.2)
    payload = handler.requests_seen[-1][1]
    assert "voice" not in payload and payload["speed"] == 1.2
    assert audio == handler.speech_body


def test_text_to_speech_empty_text_makes_no_request(tts_server):
    handler, url = tts_server
    assert TTSClient(url).text_to_speech(model="kokoro", text="   ") == b""
    assert handler.requests_seen == []


def test_text_to_speech_reports_server_errors(tts_server):
    handler, url = tts_server
    handler.speech_status = 400
    handler.speech_body = b'{"detail": "Voice not found"}'
    handler.speech_type = "application/json"
    with pytest.raises(TTSServerError, match="400.*Voice not found"):
        TTSClient(url).text_to_speech(model="kokoro", text="Salut", voice="nope")

    handler.speech_status = 200  # 200 but JSON instead of audio
    with pytest.raises(TTSServerError, match="audio"):
        TTSClient(url).text_to_speech(model="kokoro", text="Salut")


def test_text_to_speech_unreachable_and_missing_url():
    with pytest.raises(TTSServerError, match="injoignable"):
        TTSClient("http://127.0.0.1:9", timeout=2).text_to_speech(model="kokoro", text="Salut")
    with pytest.raises(TTSServerError, match="URL"):
        TTSClient("").text_to_speech(model="kokoro", text="Salut")


def test_list_voices_tries_known_routes(tts_server):
    handler, url = tts_server
    assert TTSClient(url).list_voices() == []  # no listing endpoint at all
    handler.routes["/v1/voices"] = ["estelle"]
    assert TTSClient(url).list_voices() == ["estelle"]
    handler.routes["/v1/audio/voices"] = {"voices": [{"id": "ff_siwis"}, {"id": "af_heart"}]}
    assert TTSClient(url).list_voices() == ["ff_siwis", "af_heart"]


def test_list_models(tts_server):
    handler, url = tts_server
    assert TTSClient(url).list_models() == []
    handler.routes["/v1/models"] = {"object": "list", "data": [{"id": "kokoro"}]}
    assert TTSClient(url).list_models() == ["kokoro"]


def test_redirects_not_followed_when_disabled(monkeypatch):
    import core.tts_client as mod

    seen = {}

    class _Resp:
        status_code = 302
        content = b""
        text = ""
        headers = {"Location": "http://169.254.169.254/"}

    def fake_post(url, **kwargs):
        seen.update(kwargs)
        return _Resp()

    monkeypatch.setattr(mod.requests, "post", fake_post)
    client = TTSClient("https://tts.example.com", request_kwargs={"allow_redirects": False})
    with pytest.raises(TTSServerError, match="redirection"):
        client.text_to_speech(model="kokoro", text="Salut")
    assert seen["allow_redirects"] is False


# ── Settings & persona storage ─────────────────────────────────────────────

def test_default_settings_keep_ollama_engine():
    assert DEFAULT_SETTINGS["tts_engine"] == "ollama"
    assert DEFAULT_SETTINGS["tts_server_url"] is None
    assert DEFAULT_SETTINGS["tts_normalize_fr"] is True
    assert SettingsManager(None).get("tts_engine", "ollama") == "ollama"


_PERSONA_MD = """---
id: lexi_001
name: Lexi
voice:
  voice: alba
  server_voice: ff_siwis
  lexicon:
    iPhone: aïe-fone
    "": ignored
---

# Identity

Testeuse.

---

# System Prompt

Tu es Lexi.
"""


def test_persona_voice_server_voice_and_lexicon_round_trip(tmp_path):
    source = tmp_path / "lexi_001.md"
    source.write_text(_PERSONA_MD, encoding="utf-8")
    persona = PersonaParser.parse_file(source)
    assert persona.voice["voice"] == "alba"
    assert persona.voice["server_voice"] == "ff_siwis"
    assert persona.voice["lexicon"] == {"iPhone": "aïe-fone"}
    assert persona.voice["skip_actions"] is True

    target = tmp_path / "copy.md"
    PersonaParser.save_file(persona, target)
    again = PersonaParser.parse_file(target)
    assert again.voice == persona.voice


def test_persona_without_voice_extras_gets_defaults_and_saves_tidy(tmp_path):
    source = tmp_path / "plain_001.md"
    source.write_text(_PERSONA_MD.replace("  server_voice: ff_siwis\n  lexicon:\n    iPhone: aïe-fone\n    \"\": ignored\n", ""), encoding="utf-8")
    persona = PersonaParser.parse_file(source)
    assert persona.voice["server_voice"] == "" and persona.voice["lexicon"] == {}
    target = tmp_path / "copy.md"
    PersonaParser.save_file(persona, target)
    saved = target.read_text(encoding="utf-8")
    assert "server_voice" not in saved and "lexicon" not in saved
