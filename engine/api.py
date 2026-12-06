"""EcoLabel engine: FastAPI app.

    uvicorn engine.api:app --reload --port 8000        ->  http://localhost:8000/docs  and  /dashboard

Privacy (CLAUDE.md rule 4): prompt text never reaches the engine.  Requests carry labels, timings and lengths only;
unknown fields (for example a stray ``text``) are ignored and never stored.
"""
from __future__ import annotations

from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, ConfigDict, Field

from . import measure as measure_mod
from . import predict as predict_mod
from . import store
from .config import MODES, ROOT, SITES, STATIC_DIR, TABLES, TASKS

FIGURES_DIR = ROOT / "docs" / "figures"
ALLOWED_FIGURES = {"fig_energy_before_first_word.png", "fig_co2_by_reasoning_level.png"}

app = FastAPI(
    title="EcoLabel engine",
    description="Nutri-Score style footprint label for AI replies. Numbers come from `data/derived/*.json`, "
                "built from the MindShift 3.0 dataset (\"How Hungry is AI?\", Jegham et al.).",
    version="0.1.0",
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])



@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    """422 without echoing the offending input back: it may be a stray prompt, or a NaN that JSON cannot carry."""
    return JSONResponse(status_code=422, content={
        "detail": [{"loc": list(e["loc"]), "msg": e["msg"], "type": e["type"]} for e in exc.errors()]})


Site = Literal[SITES]  # type: ignore[valid-type]
Mode = Literal[MODES + ("auto",)]  # type: ignore[valid-type]
Task = Literal[TASKS]  # type: ignore[valid-type]


class MeasureRequest(BaseModel):
    """One measured reply.  ``total_s`` is the measured generation time: send to last token."""
    model_config = ConfigDict(extra="ignore")

    source: str = Field("extension", pattern=r"^[a-z0-9_-]{1,32}$", description="extension | popup | sdk | ...")
    site: Site
    mode: Mode = Field(description="`auto` (ChatGPT Auto) is resolved with `thinking_s`: > 0 means it thought.")
    ttft_s: float | None = Field(None, ge=0, le=7200, allow_inf_nan=False, description="seconds to the first token")
    total_s: float = Field(ge=0, le=7200, allow_inf_nan=False, description="seconds of generation, send to last token")
    thinking_s: float | None = Field(None, ge=0, le=7200, allow_inf_nan=False, description='"Thought for N s"')
    output_chars: int = Field(0, ge=0, le=10_000_000, description="length of the reply in characters (never its text)")
    task: Task | None = Field(None, description="task label from the browser classifier, if known")


class PredictRequest(BaseModel):
    """A prompt about to be sent.  The text is analysed in memory and never stored or logged."""
    model_config = ConfigDict(extra="ignore")

    text: str = Field(min_length=1, max_length=200_000)
    site: Site
    mode: Mode = Field(description="current mode of the site; `auto` returns a range instead of a single grade")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "tables": sorted(TABLES), "sites": list(SITES)}


@app.post("/api/predict")
def api_predict(req: PredictRequest) -> dict:
    """Predicted grade before sending, thinking advice and up to 2 tips: mode and length (Python twin of the browser logic).

    Needs `extension/model.json` (task T20) for the task, advice and tips; without it only the footprint is predicted.
    """
    return predict_mod.predict(req.text, req.site, req.mode)


@app.post("/api/measure")
def api_measure(req: MeasureRequest) -> dict:
    """Footprint and grade of a measured reply, what Instant would have saved, and tips.  Stores an event."""
    result = measure_mod.measure(site=req.site, mode=req.mode, total_s=req.total_s, output_chars=req.output_chars,
                                 task=req.task, thinking_s=req.thinking_s)
    # the dashboard's "saved" counts only WASTE: Instant would have been enough for this task (the policy says so)
    saving = result["saving_if_instant"]
    if not saving["policy_approved"]:
        saving = {"mode": None, "pct": 0.0, "co2_g": 0.0, "water_ml": 0.0, "energy_wh": 0.0}
    result["event_id"] = store.save_event({
        "source": req.source, "site": req.site, "mode": result["mode"], "task": req.task,
        "ttft_s": req.ttft_s, "total_s": req.total_s, "thinking_s": req.thinking_s,
        "output_chars": req.output_chars, "output_tokens": result["output_tokens"],
        "energy_wh": result["energy_wh"], "co2_g": result["co2_g"], "water_ml": result["water_ml"],
        "grade": result["grade"], "grade_min": result["grade_range"][0], "grade_max": result["grade_range"][1],
        "saving_mode": saving["mode"], "saving_pct": saving["pct"], "saving_co2_g": saving["co2_g"],
        "saving_water_ml": saving["water_ml"], "saving_energy_wh": saving["energy_wh"],
    })
    return result


@app.get("/api/stats")
def api_stats() -> dict:
    """Totals, potential savings, equivalents, grade counts and the last 50 events (newest first)."""
    return store.stats()


@app.get("/api/ml")
def api_ml() -> dict:
    """The "AI on the dataset" report: formula check, skill imputer, model grouping, greener-models finder, honest checks."""
    return TABLES["ml_report"]


@app.get("/figures/{filename}", include_in_schema=False)
def figure(filename: str):
    if filename not in ALLOWED_FIGURES or not (FIGURES_DIR / filename).exists():
        return JSONResponse(status_code=404, content={"detail": "figure not found"})
    return FileResponse(FIGURES_DIR / filename, media_type="image/png")


@app.get("/dashboard", include_in_schema=False)
def dashboard() -> FileResponse:
    return FileResponse(STATIC_DIR / "dashboard.html", media_type="text/html")


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse("/dashboard")
