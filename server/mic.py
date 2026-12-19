"""Canlı mikrofon: telefonun mikrofonu PC'de mikrofon olarak görünür.

  telefon (web/index.html "Canlı mikrofon") ──/ws/mic, int16 mono PCM──▶ VirtualMic ──▶ "CABLE Input" (VB-CABLE)
  Windows uygulamaları "CABLE Output"u mikrofon olarak seçer (Zoom, Discord, Meet, OBS, Whisper...).

İlk mesaj metin: {"rate": 48000}. Sonra her ikili mesaj ~5 ms ses. Gecikmeyi küçük tutan şey JitterBuffer:
boşalınca PREFILL_MS dolana kadar bekler (Wi-Fi sarsıntısında cızırtı yerine kısa sessizlik), MAX_MS'i aşınca
en eskiyi atıp TRIM_MS'e iner (birikmiş gecikme kalıcı olmasın). Aynı anda tek telefon: yenisi eskisini kapatır.
"""

from __future__ import annotations

import contextlib
import json
import logging
import threading
import time
from pathlib import Path

from fastapi import WebSocket, WebSocketDisconnect

from . import winaudio

DEVICE_HINT = "CABLE Input"   # VB-CABLE'ın oynatma ucu; kayıt ucu "CABLE Output" mikrofon olarak görünür
PREFILL_MS, TRIM_MS, MAX_MS = 30, 40, 120
PREV_FILE = Path(__file__).resolve().parent.parent / "data" / "mic-onceki.txt"   # sunucu çökse de eski mikrofon bilinsin
log = logging.getLogger("dikte")


class JitterBuffer:
    """int16 mono baytları; pull() her zaman istenen uzunlukta döner (eksik kısım sessizlik)."""

    def __init__(self, rate: int):
        ms = rate * 2 // 1000                      # 1 ms'nin bayt sayısı
        self.prefill, self.trim, self.max = PREFILL_MS * ms, TRIM_MS * ms, MAX_MS * ms
        self.buf = bytearray()
        self.playing = False
        self.lock = threading.Lock()

    def push(self, data: bytes) -> None:
        with self.lock:
            self.buf += data
            if len(self.buf) > self.max:
                del self.buf[:len(self.buf) - self.trim & ~1]   # çift bayta hizalı kes: örnek ortadan bölünmesin

    def pull(self, nbytes: int) -> bytes:
        with self.lock:
            if not self.playing:
                if len(self.buf) < self.prefill:
                    return bytes(nbytes)
                self.playing = True
            out = bytes(self.buf[:nbytes])
            del self.buf[:nbytes]
            if len(out) < nbytes:                  # boşaldı: bir dahaki sefere yeniden doldurarak başla
                self.playing = False
                out += bytes(nbytes - len(out))
            return out


def find_device(hint: str = DEVICE_HINT) -> int | None:
    """Önce WASAPI (en düşük gecikme), yoksa adı tutan herhangi bir oynatma aygıtı."""
    import sounddevice as sd
    found = [(sd.query_hostapis(d["hostapi"])["name"], i) for i, d in enumerate(sd.query_devices())
             if d["max_output_channels"] and hint.lower() in d["name"].lower()]
    found.sort(key=lambda x: "WASAPI" not in x[0])
    return found[0][1] if found else None


class VirtualMic:
    def __init__(self, hint: str = DEVICE_HINT):
        self.hint = hint
        self.current: WebSocket | None = None
        self.sync_default()                         # açılışta: önceki çalışmadan CABLE'da kaldıysa geri al

    def sync_default(self) -> None:
        """Varsayılan mikrofon: canlı mikrofon açıkken CABLE Output, kapanınca öncekine döner.
        Senkron ve ~30 ms: arada await olmadığı için üst üste açılıp kapanan bağlantılar yarışamaz.
        Kullanıcı arada başka mikrofon seçtiyse ona dokunulmaz."""
        try:
            cable = winaudio.find_capture("CABLE Output")
            if not cable:
                return
            cur = winaudio.default_capture()
            if self.current is not None:
                if cur != cable:
                    PREV_FILE.write_text(cur, encoding="utf-8")
                    winaudio.set_default(cable)
                    log.info("Varsayılan mikrofon: CABLE Output (önceki %s)", cur)
            elif PREV_FILE.exists():
                prev = PREV_FILE.read_text(encoding="utf-8").strip()
                PREV_FILE.unlink()
                if cur == cable and prev and prev != cable:
                    winaudio.set_default(prev)
                    log.info("Varsayılan mikrofon geri alındı: %s", prev)
        except Exception:
            log.exception("Varsayılan mikrofon değiştirilemedi")

    async def handle(self, ws: WebSocket) -> None:
        import sounddevice as sd
        await ws.accept()
        dev = find_device(self.hint)
        if dev is None and self.current is None:   # PortAudio aygıtları açılışta sayar: sonradan kurulan sürücü için yeniden say
            sd._terminate()
            sd._initialize()
            dev = find_device(self.hint)
        if dev is None:
            await ws.send_json({"error": f"PC'de '{self.hint}' yok: VB-CABLE kurulu değil"})
            await ws.close(code=4404)
            return
        if self.current is not None:               # tek telefon: eskisini kapat
            with contextlib.suppress(Exception):
                await self.current.close(code=4000)
        self.current = ws
        stream = None
        t0 = last = time.monotonic()
        gap = 0.0                                  # en uzun sessiz aralık: iOS arka planda akışı kesiyor mu, kayıttan görülür
        try:
            rate = int(json.loads(await ws.receive_text())["rate"])
            jb = JitterBuffer(rate)

            def cb(outdata, frames, _time, _status) -> None:
                outdata[:] = jb.pull(frames * 2)

            kw = {}
            if "WASAPI" in sd.query_hostapis(sd.query_devices(dev)["hostapi"])["name"]:
                kw["extra_settings"] = sd.WasapiSettings(auto_convert=True)   # telefonun hızı aygıtınkinden farklı olabilir
            stream = sd.RawOutputStream(samplerate=rate, channels=1, dtype="int16", device=dev,
                                        latency="low", callback=cb, **kw)
            stream.start()
            await ws.send_json({"ok": True, "device": sd.query_devices(dev)["name"],
                                "latency_ms": round(stream.latency * 1000)})
            log.info("Canlı mikrofon açık: %s Hz → %s", rate, sd.query_devices(dev)["name"])
            self.sync_default()
            while True:
                msg = await ws.receive()
                if msg["type"] == "websocket.disconnect":
                    break
                if msg.get("bytes"):
                    now = time.monotonic()
                    gap, last = max(gap, now - last), now
                    jb.push(msg["bytes"])
        except WebSocketDisconnect:
            pass
        except RuntimeError as e:          # kapanmış sokete okuma; nedenini görmek için kayda düş
            log.info("Canlı mikrofon soketi: %s", e)
        except Exception as e:
            log.exception("Canlı mikrofon hatası")
            with contextlib.suppress(Exception):
                await ws.send_json({"error": str(e)})
        finally:
            if stream is not None:
                stream.stop()
                stream.close()
            if self.current is ws:          # yerini yeni telefon aldıysa varsayılanı o tutar
                self.current = None
                self.sync_default()
            log.info("Canlı mikrofon kapandı (%.0f sn, en uzun boşluk %.0f ms)", time.monotonic() - t0, gap * 1000)
