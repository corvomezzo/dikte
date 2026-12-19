"""Dikte sunucusu.

İki dinleyici açar:
- HTTPS (varsayılan 8443): telefon arayüzü + /api/* (token gerekli)
- HTTP  (varsayılan 8080): yalnızca kurulum sayfası ve CA sertifikası indirme

Çalıştırma: `uv run python -m server.main [--backend faster-whisper]`
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import logging
import secrets
import time
import tomllib
from pathlib import Path

import qrcode
import uvicorn
from fastapi import FastAPI, HTTPException, Request, WebSocket
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response

from . import certs, inject
from .mic import VirtualMic
from .refine import MODES, GeminiRefiner, RefineError, load_dotenv, make_refiner
from .stt import Transcriber, make_backend

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
WEB = ROOT / "web"
MAX_AUDIO_BYTES = 50 * 1024 * 1024  # ~1 saatlik AAC; daha büyüğü bellek tüketme denemesi sayılır
MAX_TEXT_CHARS = 20_000
MAX_PHOTO_BYTES = 15 * 1024 * 1024
PHOTO_MAX_SIDE = 2000
PHOTO_DIR = ROOT / "_gelen-foto"
FILE_DIR = ROOT / "_gelen-dosya"   # telefondan gelen her türlü dosya (git dışı)
MAX_FILE_BYTES = 8 * 1024 * 1024 * 1024  # 4K iPhone videosu GB'larca; diske akıtılır, belleğe alınmaz
_TR = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def safe_name(name: str) -> str:
    """Telefondan gelen dosya adını ASCII, yol içermeyen bir ada çevirir."""
    import re
    base = name.replace("\\", "/").rsplit("/", 1)[-1].translate(_TR)
    base = re.sub(r"[^A-Za-z0-9._-]+", "-", base).strip("-.")
    return base[-120:] or "dosya"
# "Gönder + Enter": yazı/resim yapıştırıldıktan sonra Enter'dan önce bekleme. Wave/Terminal'de metin panodan
# yapıştırılır ve hemen gelen Enter yapıştırmadan önce işlenebilir; resim yapıştırma daha yavaş.
ENTER_DELAY_TEXT_S = 0.6
ENTER_DELAY_IMAGE_S = 1.2
log = logging.getLogger("dikte")


def load_config() -> dict:
    return tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))


def load_token() -> str:
    p = DATA / "token.txt"
    if not p.exists():
        p.write_text(secrets.token_urlsafe(16))
    return p.read_text().strip()


def prepare_photo(raw: bytes) -> tuple[bytes, list[int]]:
    """Resmi açar (EXIF yönü uygulanır), uzun kenarı PHOTO_MAX_SIDE px yapar, JPEG verir."""
    import io

    from PIL import Image, ImageOps

    img = Image.open(io.BytesIO(raw))
    img = ImageOps.exif_transpose(img)
    img.thumbnail((PHOTO_MAX_SIDE, PHOTO_MAX_SIDE))
    if img.mode != "RGB":
        img = img.convert("RGB")
    out = io.BytesIO()
    img.save(out, "JPEG", quality=88)
    return out.getvalue(), list(img.size)


def create_app(cfg: dict, transcriber: Transcriber, token: str,
               refiner: GeminiRefiner | None = None, refiner_error: str = "") -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    inj = cfg["inject"]
    history = inject.TypedHistory()
    typing_lock = asyncio.Lock()  # yazma ve geri alma birbirine karışmasın, geçmiş sırası doğru kalsın

    def check(req: Request) -> None:
        if not secrets.compare_digest(req.headers.get("x-token", ""), token):
            raise HTTPException(401, "geçersiz token")

    sep = " " if inj.get("trailing_space", True) else ""

    def inject_mode() -> str:
        return inject.pick_mode(inj.get("mode", "type"), inj.get("paste_apps", []))

    async def type_and_record(text: str) -> int:
        async with typing_lock:
            hwnd = inject.foreground_window()
            await asyncio.to_thread(inject.inject, text, inject_mode())
            return history.push(hwnd, text)

    async def press_enter(delay: float) -> None:
        """Gönder + Enter: yazılanın (ya da resmin) ardından odaktaki pencerede Enter."""
        await asyncio.sleep(delay)
        async with typing_lock:
            hwnd = inject.foreground_window()
            await asyncio.to_thread(inject.press, "enter")
            history.push(hwnd, "\n")

    def wants_enter(req: Request) -> bool:
        return req.query_params.get("enter") == "1"

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-store"})

    # Canlı mikrofon ekranındaki rezonans küresi
    orb_files = {"rezonans.js": WEB / "orb" / "rezonans.js"}

    @app.get("/orb/{name}")
    async def orb_file(name: str) -> FileResponse:
        p = orb_files.get(name)
        if p is None or not p.exists():
            raise HTTPException(404, "yok")
        return FileResponse(p, media_type="text/javascript", headers={"Cache-Control": "no-cache"})

    @app.get("/mic")
    async def mic_page(req: Request) -> FileResponse:
        log.info("Mikrofon sayfası istendi: %s %s", req.client.host if req.client else "?", req.headers.get("user-agent", "")[:120])
        return FileResponse(WEB / "mic.html", headers={"Cache-Control": "no-cache"})

    @app.get("/livemic.js")
    async def livemic_js() -> FileResponse:
        return FileResponse(WEB / "livemic.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})

    @app.get("/mic-icon.svg")
    async def mic_icon() -> FileResponse:
        return FileResponse(WEB / "mic-icon.svg", media_type="image/svg+xml")

    @app.get("/pcm-worklet.js")
    async def pcm_worklet() -> FileResponse:
        return FileResponse(WEB / "pcm-worklet.js", media_type="text/javascript",
                            headers={"Cache-Control": "no-cache"})

    # Canlı mikrofon: telefonun sesi VB-CABLE'a akar, PC'de "CABLE Output" mikrofon olarak görünür (mic.py)
    vmic = VirtualMic()

    @app.websocket("/ws/mic")
    async def mic_ws(ws: WebSocket) -> None:
        if not secrets.compare_digest(ws.query_params.get("t", ""), token):
            await ws.close(code=4401)
            return
        await vmic.handle(ws)

    @app.get("/manifest.webmanifest")
    async def manifest() -> FileResponse:
        return FileResponse(WEB / "manifest.webmanifest", media_type="application/manifest+json")

    @app.get("/icon.svg")
    async def icon() -> FileResponse:
        return FileResponse(WEB / "icon.svg", media_type="image/svg+xml")

    @app.get("/api/ping")
    async def ping(req: Request) -> dict:
        check(req)
        return {"ok": True, "backend": transcriber.backend.name,
                "refine_model": refiner.model if refiner else None, "refine_error": refiner_error}

    @app.post("/api/transcribe")
    async def transcribe(req: Request) -> JSONResponse:
        check(req)
        if int(req.headers.get("content-length") or 0) > MAX_AUDIO_BYTES:
            raise HTTPException(413, "ses çok büyük")
        audio = await req.body()
        if not audio:
            raise HTTPException(400, "boş ses")
        if len(audio) > MAX_AUDIO_BYTES:
            raise HTTPException(413, "ses çok büyük")
        mode = req.query_params.get("mode", "raw")
        if mode not in MODES:
            raise HTTPException(400, "bilinmeyen mod")
        try:
            text, info = await transcriber.transcribe(audio)
        except Exception as e:  # ffmpeg / backend hatasını telefona göster
            log.exception("transcribe hatası")
            raise HTTPException(500, str(e)) from e
        info.update(mode=mode, transcript=text, refined=False)
        if text and mode != "raw":
            if refiner is None:
                info["refine_error"] = refiner_error or "düzenleme kapalı"
            else:
                t = time.perf_counter()
                try:
                    out = await refiner.refine(text, mode)
                    info["refined"] = out != text
                    text = out
                except RefineError as e:  # kota/ağ/zaman aşımı: ham metinle devam
                    info["refine_error"] = str(e)
                    log.warning("düzenleme başarısız: %s", e)
                info["refine_s"] = round(time.perf_counter() - t, 3)
        chunk = 0
        if text and req.query_params.get("inject", "1") == "1":
            chunk = await type_and_record(text + sep)
            if wants_enter(req):
                await press_enter(ENTER_DELAY_TEXT_S)
                info["enter"] = True
        # canlı önizleme (live=1) her 2-3 sn gelir: günlüğü doldurmasın
        (log.debug if req.query_params.get("live") == "1" else log.info)("%s  %s", info, text)
        return JSONResponse({"text": text, "typed": bool(chunk), "chunk": chunk, **info})

    @app.post("/api/replace")
    async def replace(req: Request) -> JSONResponse:
        """Son yazılan parçayı başka metinle değiştirir (ör. düzenlenmiş → ham)."""
        check(req)
        body = await req.json()
        cid, text = int(body.get("chunk", 0)), str(body.get("text", ""))[:MAX_TEXT_CHARS]
        async with typing_lock:
            hwnd = inject.foreground_window()
            n = history.take_if_last(hwnd, cid)
            if n is None:
                return JSONResponse({"detail": "Bu dikte artık en son yazılan değil ya da pencere değişti"},
                                    status_code=409)
            await asyncio.to_thread(inject.backspace, n)
            await asyncio.to_thread(inject.inject, text + sep, inject_mode())
            new = history.push(hwnd, text + sep)
        return JSONResponse({"chunk": new})

    @app.post("/api/type")
    async def type_text(req: Request) -> dict:
        check(req)
        body = await req.json()
        text = str(body.get("text", ""))[:MAX_TEXT_CHARS]
        chunk = 0
        if text:
            # "sep": dikte sonucu, config'teki boşluk eklenir (telefon anahtarları yazma anında okur)
            chunk = await type_and_record(text + (sep if body.get("sep") is True else ""))
            # "enter": true (ya da ?enter=1) → yazdıktan sonra Enter, tek istekte
            if body.get("enter") is True or wants_enter(req):
                await press_enter(ENTER_DELAY_TEXT_S)
        return {"ok": True, "chunk": chunk}

    @app.post("/api/file")
    async def file_in(req: Request) -> JSONResponse:
        """Telefondan gelen dosya (resim ve ses dışı): _gelen-dosya/ altına kaydedilir, tam yolu odaktaki
        pencereye yazılır (yapay zeka ajanları yolu okur). Ad x-name başlığında, URL kodlu. ?paste=0 yalnız kaydeder."""
        from urllib.parse import unquote
        check(req)
        if int(req.headers.get("content-length") or 0) > MAX_FILE_BYTES:
            raise HTTPException(413, "dosya çok büyük (en fazla 8 GB)")
        FILE_DIR.mkdir(exist_ok=True)
        name = safe_name(unquote(req.headers.get("x-name", "")))
        stamp = time.strftime("%y%m%d-%H%M%S")
        path, n = FILE_DIR / f"{stamp}-{name}", 1
        while path.exists():
            path, n = FILE_DIR / f"{stamp}-{n}-{name}", n + 1
        part, size = path.with_name(path.name + ".part"), 0
        try:
            with part.open("wb") as fh:          # tam kalite: bayt bayt diske, yarım kalan .part silinir
                async for chunk in req.stream():
                    size += len(chunk)
                    if size > MAX_FILE_BYTES:
                        raise HTTPException(413, "dosya çok büyük (en fazla 8 GB)")
                    fh.write(chunk)
            if not size:
                raise HTTPException(400, "boş dosya")
            part.replace(path)
        finally:
            part.unlink(missing_ok=True)
        typed = False
        if req.query_params.get("paste", "1") == "1":
            await type_and_record(f'"{path}"' + sep)
            typed = True
            if wants_enter(req):
                await press_enter(ENTER_DELAY_TEXT_S)
        log.info("dosya %s %s kb", path.name, size // 1024)
        return JSONResponse({"ok": True, "file": path.name, "path": str(path), "kb": size // 1024, "typed": typed})

    @app.post("/api/pano")
    async def pano(req: Request) -> JSONResponse:
        """iOS Kısayolu için tek uç: gövde ne ise o. Content-Type image/* → resim olarak yapıştır,
        değilse UTF-8 metin olarak yaz. ?enter=1 → ardından Enter (Gönder + Enter)."""
        check(req)
        if int(req.headers.get("content-length") or 0) > MAX_PHOTO_BYTES:
            raise HTTPException(413, "çok büyük (en fazla 15 MB)")
        raw = await req.body()
        if not raw:
            raise HTTPException(400, "pano boş")
        if len(raw) > MAX_PHOTO_BYTES:
            raise HTTPException(413, "çok büyük (en fazla 15 MB)")
        ctype = req.headers.get("content-type", "").lower()
        if ctype.startswith("image/"):
            r = await save_and_paste_photo(raw, True)
            if wants_enter(req):
                await press_enter(ENTER_DELAY_IMAGE_S)
            return JSONResponse({**r, "kind": "image"})
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            # Tipi belirtilmemiş resim (Kısayol bazen application/octet-stream yollar)
            try:
                r = await save_and_paste_photo(raw, True)
            except HTTPException:
                raise HTTPException(415, "metin ya da resim değil") from None
            if wants_enter(req):
                await press_enter(ENTER_DELAY_IMAGE_S)
            return JSONResponse({**r, "kind": "image"})
        text = text.lstrip("﻿")[:MAX_TEXT_CHARS]
        if not text.strip():
            raise HTTPException(400, "pano boş")
        await type_and_record(text)
        if wants_enter(req):
            await press_enter(ENTER_DELAY_TEXT_S)
        return JSONResponse({"ok": True, "kind": "text", "chars": len(text)})

    @app.post("/api/key/{key}")
    async def key(key: str, req: Request) -> dict:
        check(req)
        if key not in inject.SPECIAL_KEYS:
            raise HTTPException(400, "bilinmeyen tuş")
        async with typing_lock:
            hwnd = inject.foreground_window()
            await asyncio.to_thread(inject.press, key)
            if key == "backspace":
                history.on_backspace()
            else:
                history.push(hwnd, {"space": " ", "enter": "\n", "tab": "\t"}[key])
        return {"ok": True}

    @app.post("/api/photo")
    async def photo(req: Request) -> JSONResponse:
        """Telefondan gelen fotoğraf: küçült, diske kaydet, panoya resim olarak koy,
        odaktaki pencereye yapıştır (?paste=0 ise yalnız panoya, tuş vuruşu yok: test için)."""
        check(req)
        if int(req.headers.get("content-length") or 0) > MAX_PHOTO_BYTES:
            raise HTTPException(413, "fotoğraf çok büyük (en fazla 15 MB)")
        if not req.headers.get("content-type", "").lower().startswith("image/"):
            raise HTTPException(415, "yalnız resim yüklenebilir")
        raw = await req.body()
        if not raw:
            raise HTTPException(400, "boş fotoğraf")
        if len(raw) > MAX_PHOTO_BYTES:
            raise HTTPException(413, "fotoğraf çok büyük (en fazla 15 MB)")
        do_paste = req.query_params.get("paste", "1") == "1"
        r = await save_and_paste_photo(raw, do_paste)
        if do_paste and wants_enter(req):
            await press_enter(ENTER_DELAY_IMAGE_S)
        return JSONResponse(r)

    async def save_and_paste_photo(raw: bytes, do_paste: bool) -> dict:
        try:
            jpg, size = await asyncio.to_thread(prepare_photo, raw)
        except Exception as e:
            raise HTTPException(415, "resim okunamadı") from e
        PHOTO_DIR.mkdir(exist_ok=True)
        path = PHOTO_DIR / (time.strftime("%y%m%d-%H%M%S") + ".jpg")
        n = 1
        while path.exists():
            path = PHOTO_DIR / (time.strftime("%y%m%d-%H%M%S") + f"-{n}.jpg")
            n += 1
        path.write_bytes(jpg)
        async with typing_lock:
            exe = inject.foreground_exe()
            try:
                key = await asyncio.to_thread(inject.paste_image, jpg, do_paste)
            except Exception as e:
                log.exception("fotoğraf yapıştırma hatası")
                raise HTTPException(500, f"panoya konamadı: {e}") from e
        log.info("fotoğraf %s %s kb pencere=%s kısayol=%s", path.name, len(jpg) // 1024, exe, key)
        return {"ok": True, "file": path.name, "size": size, "kb": len(jpg) // 1024,
                "app": exe, "key": key, "pasted": do_paste}

    @app.post("/api/undo")
    async def undo(req: Request) -> dict:
        """Son dikteyi (all=1 ise bu penceredeki tüm dikteleri) Backspace ile siler."""
        check(req)
        everything = req.query_params.get("all") == "1"
        async with typing_lock:
            hwnd = inject.foreground_window()
            n = history.take(hwnd, everything)
            if n:
                await asyncio.to_thread(inject.backspace, n)
        return {"deleted": n, "remaining": len(history.chunks)}

    return app


def qr_svg(data: str) -> str:
    """URL'yi satır içi SVG QR koda çevirir (PIL gerekmez)."""
    import io

    import qrcode.image.svg
    img = qrcode.make(data, image_factory=qrcode.image.svg.SvgPathImage, border=2)
    buf = io.BytesIO()
    img.save(buf)
    return buf.getvalue().decode("utf-8").split("?>", 1)[-1]


def create_setup_app(ca_path: Path, app_url: str, pc: dict | None = None) -> FastAPI:
    """HTTP kurulum uygulaması. / ve /ca.crt ağdaki herkese açıktır (token içermez).
    /pc yalnız bu bilgisayardan (127.0.0.1) açılır: token'lı QR kodlar oradadır."""
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    html = (WEB / "setup.html").read_text(encoding="utf-8").replace("{{APP_URL}}", app_url)

    @app.get("/")
    async def setup() -> HTMLResponse:
        return HTMLResponse(html)

    @app.get("/ca.crt")
    async def ca() -> Response:
        # iOS bu MIME türünü görünce "Profil indirildi" akışını başlatır
        return Response(ca_path.read_bytes(), media_type="application/x-x509-ca-cert",
                        headers={"Content-Disposition": 'attachment; filename="dikte-ca.crt"'})

    @app.get("/pc")
    async def pc_page(req: Request) -> HTMLResponse:
        host = req.client.host if req.client else ""
        if pc is None or host not in ("127.0.0.1", "::1", "localhost", "testclient"):
            raise HTTPException(403, "Bu sayfa yalnız sunucunun çalıştığı bilgisayarda açılır")
        page = (WEB / "pc.html").read_text(encoding="utf-8")
        for k, v in pc.items():
            page = page.replace("{{" + k.upper() + "}}", v)
            page = page.replace("{{QR_" + k.upper() + "}}", qr_svg(v))
        return HTMLResponse(page, headers={"Cache-Control": "no-store"})

    return app


def backend_label(name: str) -> str:
    if name != "whispercpp":
        return name
    tur = ROOT / "bin" / "whisper-tur.txt"
    kind = tur.read_text(encoding="ascii").strip() if tur.exists() else ""
    return {"vulkan": "whisper.cpp (ekran kartı)", "cpu": "whisper.cpp (işlemci)"}.get(kind, "whisper.cpp")


def print_qr(url: str) -> None:
    qr = qrcode.QRCode(border=1)
    qr.add_data(url)
    qr.make()
    qr.print_ascii(invert=True)


async def amain(backend_override: str | None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = load_config()
    DATA.mkdir(exist_ok=True)
    srv = cfg["server"]
    hosts = srv.get("hosts") or certs.lan_ips()
    ip = srv["hosts"][0] if srv.get("hosts") else certs.primary_ip()
    name = certs.mdns_name(srv.get("name", "auto"))
    if name:
        hosts = [*hosts, name]
    ca_p, cert_p, key_p = certs.ensure_certs(DATA / "certs", hosts)
    addr = name or ip  # QR ve ana ekran uygulaması IP yerine adı kullanır
    token = load_token()

    backend = make_backend(cfg, backend_override)
    log.info("STT backend başlatılıyor: %s", backend.name)
    await backend.start()
    transcriber = Transcriber(backend)

    load_dotenv(ROOT / ".env")
    refiner, refiner_error = None, ""
    try:
        refiner = make_refiner(cfg)
        if refiner:
            await refiner.start()
            log.info("Düzenleme modeli: %s", refiner.model)
    except RefineError as e:  # anahtar yok/geçersiz: Ham mod yine çalışır
        refiner, refiner_error = None, str(e)
        log.warning("Düzenleme kapalı: %s", e)

    app_url = f"https://{addr}:{srv['https_port']}/#t={token}"
    setup_url = f"http://{ip}:{srv['http_port']}/"
    main_server = uvicorn.Server(uvicorn.Config(
        create_app(cfg, transcriber, token, refiner, refiner_error), host="0.0.0.0",
        port=srv["https_port"], ssl_certfile=str(cert_p), ssl_keyfile=str(key_p), log_level="warning"))
    setup_server = uvicorn.Server(uvicorn.Config(
        # Kurulum sayfası kimlik doğrulamasız HTTP'dir: token'lı adresi ASLA buraya koymayın
        create_setup_app(ca_p, f"https://{addr}:{srv['https_port']}/", pc={
            "setup_url": setup_url, "app_url": app_url,
            "app_ip_url": f"https://{ip}:{srv['https_port']}/#t={token}",
            "mic_url": f"https://{addr}:{srv['https_port']}/mic#t={token}",
            "mic_ip_url": f"https://{ip}:{srv['https_port']}/mic#t={token}",
            "pc_url": f"http://127.0.0.1:{srv['http_port']}/pc",
            "backend": backend_label(backend.name)}), host="0.0.0.0", port=srv["http_port"], log_level="warning"))

    print("\n=== Dikte hazır ===")
    print(f"İlk kurulum (iPhone, sertifika): {setup_url}")
    print(f"Uygulama: {app_url}")
    if name:
        print(f"Ad çözülmezse (IP ile): https://{ip}:{srv['https_port']}/#t={token}")
    print(f"Mikrofon (telefon PC mikrofonu olur): https://{addr}:{srv['https_port']}/mic#t={token}")
    print(f"Bu bilgisayarda kurulum ekranı (QR kodlar): http://127.0.0.1:{srv['http_port']}/pc\n")
    print_qr(app_url)
    print("Ctrl+C ile kapatın.\n")

    async def watch_ips() -> None:
        # Ağ adresi değişirse (ör. VPN sonradan açıldı, Wi-Fi değişti) sertifika yenilenir ve açık SSL bağlamına yüklenir; yeni bağlantılar yeni sertifikayı görür.
        while True:
            await asyncio.sleep(30)
            if srv.get("hosts"):
                return
            try:
                now = [*certs.lan_ips(), *([name] if name else [])]
                before = cert_p.stat().st_mtime_ns
                certs.ensure_certs(DATA / "certs", now)
                if cert_p.stat().st_mtime_ns != before and main_server.config.ssl:
                    main_server.config.ssl.load_cert_chain(str(cert_p), str(key_p))
                    log.info("Adresler değişti, sertifika yenilendi: %s", now)
            except Exception:
                log.exception("Sertifika yenilenemedi")

    ip_task = asyncio.create_task(watch_ips())
    try:
        await asyncio.gather(main_server.serve(), setup_server.serve())
    finally:
        ip_task.cancel()
        with contextlib.suppress(Exception):
            await backend.stop()
        if refiner:
            with contextlib.suppress(Exception):
                await refiner.aclose()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", choices=["whispercpp", "faster-whisper"])
    args = ap.parse_args()
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(amain(args.backend))


if __name__ == "__main__":
    main()
