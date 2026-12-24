"""FastAPI application wrapping logicsynth_api.handlers (Section 5.4)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .handlers import (
    BadRequestError,
    handle_benchmark,
    handle_health,
    handle_simulate,
    handle_synthesize,
)

BASE_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = BASE_DIR / "web"
LEAN_FILE = BASE_DIR / "lean" / "LogicSynth.lean"

app = FastAPI(
    title="LogicSynth API",
    description="Trình tổng hợp mạch logic tổ hợp — Đề tài 35 (Toán rời rạc)",
    version="1.0.0",
)


@app.get("/api/health")
async def api_health() -> dict[str, Any]:
    return handle_health()


@app.post("/api/synthesize")
async def api_synthesize(request: Request) -> JSONResponse:
    try:
        payload = await request.json()
    except Exception:
        return JSONResponse({"ok": False, "error": "JSON không hợp lệ"}, status_code=400)
    try:
        result = handle_synthesize(payload)
        return JSONResponse(result, status_code=200)
    except BadRequestError as exc:
        return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)
    except Exception as exc:
        return JSONResponse({"ok": False, "error": f"Lỗi dữ liệu đầu vào: {exc}"}, status_code=400)


@app.post("/api/simulate")
async def api_simulate(request: Request) -> JSONResponse:
    try:
        payload = await request.json()
    except Exception:
        return JSONResponse({"ok": False, "error": "JSON không hợp lệ"}, status_code=400)
    try:
        result = handle_simulate(payload)
        return JSONResponse(result, status_code=200)
    except BadRequestError as exc:
        return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)
    except Exception as exc:
        return JSONResponse({"ok": False, "error": f"Lỗi mô phỏng: {exc}"}, status_code=400)


@app.post("/api/benchmark")
async def api_benchmark(request: Request) -> JSONResponse:
    try:
        payload = await request.json()
    except Exception:
        payload = {}
    try:
        result = handle_benchmark(payload)
        return JSONResponse(result, status_code=200)
    except Exception as exc:
        return JSONResponse({"ok": False, "error": f"Lỗi thực nghiệm: {exc}"}, status_code=400)


@app.get("/api/lean")
async def api_lean() -> JSONResponse:
    if LEAN_FILE.exists():
        return JSONResponse({"ok": True, "filename": "lean/LogicSynth.lean", "code": LEAN_FILE.read_text(encoding="utf-8")})
    return JSONResponse({"ok": False, "error": "Không tìm thấy tệp Lean"}, status_code=404)


# Serve static source files for Pyodide mode and web UI
if (BASE_DIR / "logicsynth").exists():
    app.mount("/logicsynth", StaticFiles(directory=str(BASE_DIR / "logicsynth")), name="logicsynth")
if (BASE_DIR / "logicsynth_api").exists():
    app.mount("/logicsynth_api", StaticFiles(directory=str(BASE_DIR / "logicsynth_api")), name="logicsynth_api")
if (BASE_DIR / "lean").exists():
    app.mount("/lean", StaticFiles(directory=str(BASE_DIR / "lean")), name="lean")
if (BASE_DIR / "data").exists():
    app.mount("/data", StaticFiles(directory=str(BASE_DIR / "data")), name="data")

if WEB_DIR.exists():
    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(str(WEB_DIR / "index.html"))

    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")
