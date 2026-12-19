"""Gönder + Enter (?enter=1) ve iOS Kısayolu ucu /api/pano: gerçek tuş/pano yok."""

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from server import inject, main

H = {"x-token": "t"}


class FakeTranscriber:
    class backend:
        name = "fake"

    async def transcribe(self, audio):
        return "merhaba", {"audio_s": 1.0, "stt_s": 0.1}


@pytest.fixture
def ev(monkeypatch, tmp_path):
    out = []
    monkeypatch.setattr(main, "ENTER_DELAY_TEXT_S", 0)
    monkeypatch.setattr(main, "ENTER_DELAY_IMAGE_S", 0)
    monkeypatch.setattr(main, "PHOTO_DIR", tmp_path)
    monkeypatch.setattr(inject, "foreground_window", lambda: 42)
    monkeypatch.setattr(inject, "foreground_exe", lambda: "wave.exe")
    monkeypatch.setattr(inject, "inject", lambda text, mode="type": out.append(text))
    monkeypatch.setattr(inject, "press", lambda key: out.append(("KEY", key)))
    monkeypatch.setattr(inject, "paste_image", lambda data, keys=True: out.append("IMG") or "alt+v")
    return out


def client():
    return TestClient(main.create_app({"inject": {"mode": "type", "trailing_space": True}},
                                      FakeTranscriber(), "t"))


def png() -> bytes:
    b = io.BytesIO()
    Image.new("RGB", (8, 8), (255, 0, 0)).save(b, "PNG")
    return b.getvalue()


def test_transcribe_enter_after_text(ev):
    c = client()
    c.post("/api/transcribe", content=b"x", headers=H)
    assert ev == ["merhaba "]
    ev.clear()
    assert c.post("/api/transcribe?enter=1", content=b"x", headers=H).json()["enter"] is True
    assert ev == ["merhaba ", ("KEY", "enter")]


def test_type_enter_flag(ev):
    c = client()
    c.post("/api/type", json={"text": "a", "enter": False}, headers=H)
    c.post("/api/type", json={"text": "b", "enter": True}, headers=H)
    assert ev == ["a", "b", ("KEY", "enter")]


def test_photo_enter(ev):
    c = client()
    h = {**H, "content-type": "image/png"}
    assert c.post("/api/photo", content=png(), headers=h).status_code == 200
    assert c.post("/api/photo?enter=1", content=png(), headers=h).status_code == 200
    assert ev == ["IMG", "IMG", ("KEY", "enter")]


def test_pano_text_and_image(ev):
    c = client()
    r = c.post("/api/pano?enter=1", content="Merhaba İstanbul".encode(), headers={**H, "content-type": "text/plain"})
    assert r.json()["kind"] == "text"
    r = c.post("/api/pano?enter=1", content=png(), headers={**H, "content-type": "image/png"})
    assert r.json()["kind"] == "image"
    # tipi belirsiz resim de resim sayılır
    r = c.post("/api/pano", content=png(), headers={**H, "content-type": "application/octet-stream"})
    assert r.json()["kind"] == "image"
    assert ev == ["Merhaba İstanbul", ("KEY", "enter"), "IMG", ("KEY", "enter"), "IMG"]


def test_pano_rejects_empty_and_no_token(ev):
    c = client()
    assert c.post("/api/pano", content=b"", headers=H).status_code == 400
    assert c.post("/api/pano", content=b"   ", headers=H).status_code == 400
    assert c.post("/api/pano", content=b"x").status_code == 401
    assert ev == []
