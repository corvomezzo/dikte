"""Canlı mikrofon tamponu: ön doldurma, boşalma, birikmiş gecikmeyi kesme."""

from server.mic import JitterBuffer

RATE = 48000
MS = RATE * 2 // 1000


def test_prefill_then_play():
    jb = JitterBuffer(RATE)
    jb.push(b"\x01\x00" * (10 * MS // 2))
    assert jb.pull(MS) == bytes(MS)            # 30 ms dolmadan sessizlik
    jb.push(b"\x01\x00" * (25 * MS // 2))
    assert jb.pull(MS) == b"\x01\x00" * (MS // 2)


def test_underrun_pads_and_refills():
    jb = JitterBuffer(RATE)
    jb.push(b"\x02\x00" * (31 * MS // 2))
    out = jb.pull(40 * MS)
    assert out[:31 * MS] == b"\x02\x00" * (31 * MS // 2) and out[31 * MS:] == bytes(9 * MS)
    jb.push(b"\x02\x00" * (5 * MS // 2))
    assert jb.pull(MS) == bytes(MS)            # boşaldıktan sonra yeniden ön doldurma bekler


def test_trim_keeps_latency_low():
    jb = JitterBuffer(RATE)
    jb.push(b"\x00\x00" * (200 * MS // 2) + b"\x07\x00")
    assert len(jb.buf) == 40 * MS and len(jb.buf) % 2 == 0
    assert jb.buf[-2:] == b"\x07\x00"          # en yeni ses kalır


def test_mic_page_served():
    from fastapi.testclient import TestClient
    from server import main
    c = TestClient(main.create_app({"inject": {}}, None, "t"))
    assert "startLiveMic" in c.get("/mic").text
    assert "function startLiveMic" in c.get("/livemic.js").text
    assert c.get("/mic-icon.svg").status_code == 200


def test_default_mic_follows_live_mic(monkeypatch, tmp_path):
    from server import mic, winaudio
    state = {"cur": "HOPARLOR"}
    monkeypatch.setattr(winaudio, "find_capture", lambda n: "CABLE")
    monkeypatch.setattr(winaudio, "default_capture", lambda: state["cur"])
    monkeypatch.setattr(winaudio, "set_default", lambda i: state.update(cur=i))
    monkeypatch.setattr(mic, "PREV_FILE", tmp_path / "prev.txt")
    vm = mic.VirtualMic()
    vm.current = object(); vm.sync_default()
    assert state["cur"] == "CABLE"
    vm.sync_default()                              # ikinci bağlantı: önceki CABLE olarak yazılmaz
    assert (tmp_path / "prev.txt").read_text() == "HOPARLOR"
    vm.current = None; vm.sync_default()
    assert state["cur"] == "HOPARLOR" and not (tmp_path / "prev.txt").exists()
    # canlıyken kullanıcı başka mikrofon seçtiyse kapanınca ona dokunulmaz
    vm.current = object(); vm.sync_default(); state["cur"] = "USBMIC"
    vm.current = None; vm.sync_default()
    assert state["cur"] == "USBMIC"
    # sunucu çöktü, CABLE'da kaldı: açılışta geri alınır
    (tmp_path / "prev.txt").write_text("HOPARLOR"); state["cur"] = "CABLE"
    mic.VirtualMic()
    assert state["cur"] == "HOPARLOR"


def test_orb_files_served():
    from fastapi.testclient import TestClient
    from server import main
    c = TestClient(main.create_app({"inject": {}}, None, "t"))
    assert "global.Rezonans" in c.get("/orb/rezonans.js").text
    assert c.get("/orb/..%2Fmain.py").status_code == 404
