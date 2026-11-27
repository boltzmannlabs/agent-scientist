"""Browser speech must describe the returned audio bytes, independent of provider filenames."""

import base64
import io
import wave
from pathlib import Path

import pytest


@pytest.fixture
def audio_client(tmp_path, monkeypatch):
    from starlette.testclient import TestClient
    from hermes_cli import profiles, web_server

    home = tmp_path / ".sci"
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv("HERMES_HOME", str(home))
    monkeypatch.setattr(profiles, "_get_default_hermes_home", lambda: home)
    monkeypatch.setattr(profiles, "_get_profiles_root", lambda: home / "profiles")
    for name in ("a", "b"):
        profile = home / "profiles" / name
        profile.mkdir(parents=True)
        (profile / "config.yaml").write_text("tts:\n  provider: piper\n", encoding="utf-8")
    (home / "config.yaml").write_text("{}\n", encoding="utf-8")
    with TestClient(web_server.app) as client:
        client.headers[web_server._SESSION_HEADER_NAME] = web_server._SESSION_TOKEN
        yield client, home


def _wav_bytes():
    out = io.BytesIO()
    with wave.open(out, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(22050)
        audio.writeframes(b"\0\0" * 2205)
    return out.getvalue()


@pytest.mark.parametrize("audio,mime", [
    (_wav_bytes(), "audio/wav"),
    (b"OggS" + b"\0" * 40, "audio/ogg"),
    (b"fLaC" + b"\0" * 40, "audio/flac"),
], ids=["wav", "ogg", "flac"])
def test_speech_mime_matches_bytes_and_temporary_audio_is_removed(audio_client, monkeypatch, audio, mime):
    from hermes_constants import get_hermes_home
    from tools import tts_tool

    client, _ = audio_client
    generated = []

    def synthesize(text):
        assert text == "Read this answer"
        path = get_hermes_home() / "provider-output.mp3"
        path.write_bytes(audio)
        generated.append(path)
        return {"success": True, "provider": "piper", "file_path": str(path)}

    monkeypatch.setattr(tts_tool, "text_to_speech_tool", synthesize)
    response = client.post("/api/audio/speak?profile=a", json={"text": "Read this answer"})
    assert response.status_code == 200
    body = response.json()
    assert body["mime_type"] == mime
    header, encoded = body["data_url"].split(",", 1)
    assert header == f"data:{mime};base64"
    assert base64.b64decode(encoded) == audio
    assert all(not path.exists() for path in generated)


def test_speech_synthesis_remains_profile_scoped_a_b_a(audio_client, monkeypatch):
    from hermes_constants import get_hermes_home
    from tools import tts_tool

    client, home = audio_client
    observed = []

    def synthesize(text):
        current = get_hermes_home()
        observed.append(current)
        path = current / "speech.wav"
        path.write_bytes(_wav_bytes())
        return {"success": True, "provider": "piper", "file_path": str(path)}

    monkeypatch.setattr(tts_tool, "text_to_speech_tool", synthesize)
    for profile in ("a", "b", "a"):
        response = client.post(f"/api/audio/speak?profile={profile}", json={"text": "Scoped speech"})
        assert response.status_code == 200
    assert observed == [home / "profiles" / name for name in ("a", "b", "a")]
    response = client.post("/api/audio/speak?profile=missing", json={"text": "Not authorized"})
    assert response.status_code == 404
    assert len(observed) == 3


@pytest.fixture(autouse=True)
def science_home():
    yield
