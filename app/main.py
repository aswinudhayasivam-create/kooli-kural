"""Kooli Kural: a voice-first wage audit for Tamil Nadu.

The worker speaks one note. The app matches the job to a scheduled employment,
a zone and a class, computes the statutory minimum for the week with overtime
at twice the ordinary rate, and issues a dated rate slip that cites the
notification behind the rate.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from . import compute as engine
from . import db, matcher, slip as slip_mod

BASE = Path(__file__).parent

app = FastAPI(title="Kooli Kural", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=str(BASE / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE / "templates"))


@app.on_event("startup")
def _startup() -> None:
    db.init()


# --------------------------------------------------------------------------
# Pages
# --------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    employments = db.employments()
    options = []
    for emp in employments:
        options.append(
            {
                "code": emp["code"],
                "name_en": emp["name_en"],
                "name_ta": emp["name_ta"],
                "short_en": emp["short_en"],
                "short_ta": emp["short_ta"],
                "zones": db.zones(emp["code"]),
                "classes": [
                    {"name_en": c["name_en"], "name_ta": c["name_ta"], "rates": c["basic"]}
                    for c in db.classes(emp["code"])
                ],
                "da_monthly": emp["da_monthly"],
                "order_no": emp["order_no"],
                "order_date": emp["order_date"],
            }
        )
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"options_json": json.dumps(options, ensure_ascii=False)},
    )


@app.get("/rates", response_class=HTMLResponse)
def rates_page(request: Request):
    table = []
    for emp in db.employments():
        zones = db.zones(emp["code"])
        rows = db.classes(emp["code"])
        table.append({"emp": emp, "zones": zones, "rows": rows})
    return templates.TemplateResponse(
        request=request,
        name="rates.html",
        context={"table": table, "money": slip_mod._money},
    )


@app.get("/pattern", response_class=HTMLResponse)
def pattern_page(request: Request):
    data = db.pattern()
    return templates.TemplateResponse(
        request=request,
        name="pattern.html",
        context={"data": data, "money": slip_mod._money},
    )


# --------------------------------------------------------------------------
# Reading the note
# --------------------------------------------------------------------------

class NoteIn(BaseModel):
    text: str = ""


@app.post("/api/understand")
def api_understand(body: NoteIn):
    if not body.text.strip():
        raise HTTPException(status_code=400, detail="empty")
    return matcher.understand(body.text)


# --------------------------------------------------------------------------
# Computing
# --------------------------------------------------------------------------

class ComputeIn(BaseModel):
    employment: str
    job_class: str
    zone: str
    hours_week: str
    days_worked: str = "0"
    paid_amount: str
    paid_period: str = "day"
    employer: str = ""
    transcript: str = ""


def _dec(value: str, field: str) -> Decimal:
    try:
        d = Decimal(str(value).strip())
    except (InvalidOperation, AttributeError):
        raise HTTPException(status_code=400, detail=f"{field} is not a number")
    if not d.is_finite():
        raise HTTPException(status_code=400, detail=f"{field} is not a number")
    return d


def _build(body: ComputeIn) -> dict:
    emp_row = db.employment(body.employment)
    if not emp_row:
        raise HTTPException(status_code=400, detail="unknown employment")
    cls = db.class_rates(body.employment, body.job_class)
    if not cls:
        raise HTTPException(status_code=400, detail="unknown job class")
    zone_codes = [z["code"] for z in db.zones(body.employment)]
    if body.zone not in zone_codes:
        raise HTTPException(status_code=400, detail="unknown zone")

    basic = Decimal(cls["basic"][body.zone])
    da = Decimal(emp_row["da_monthly"])

    hours = _dec(body.hours_week, "hours_week")
    days = _dec(body.days_worked or "0", "days_worked")
    paid = _dec(body.paid_amount, "paid_amount")

    if body.paid_period == "day" and days <= 0:
        raise HTTPException(
            status_code=400,
            detail="days_worked is needed when the rate is a daily rate",
        )

    try:
        result = engine.compute_week(
            basic_monthly=basic,
            da_monthly=da,
            hours_week=hours,
            days_worked=days,
            paid_amount=paid,
            paid_period=body.paid_period,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    zone_row = next(z for z in db.zones(body.employment) if z["code"] == body.zone)

    return {
        "employment": body.employment,
        "employment_name_en": emp_row["name_en"],
        "employment_name_ta": emp_row["name_ta"],
        "job_class": body.job_class,
        "job_class_ta": cls["name_ta"] or "",
        "zone": body.zone,
        "zone_label": zone_row["label"],
        "zone_definition": zone_row["definition"],
        "hours_week": str(result.hours_week),
        "days_worked": str(result.days_worked),
        "paid_amount": str(result.paid_amount),
        "paid_period": body.paid_period,
        "basic_monthly": str(result.basic_monthly),
        "da_monthly": str(result.da_monthly),
        "monthly_minimum": str(result.monthly_minimum),
        "daily_rate": str(result.daily_rate),
        "hourly_rate": str(result.hourly_rate),
        "ordinary_hours": str(result.ordinary_hours),
        "overtime_hours": str(result.overtime_hours),
        "ordinary_amount": str(result.ordinary_amount),
        "overtime_amount": str(result.overtime_amount),
        "weekly_minimum": str(result.weekly_minimum),
        "paid_weekly": str(result.paid_weekly),
        "shortfall": str(result.shortfall),
        "has_shortfall": result.has_shortfall,
        "lines": [
            {
                "label_en": r["label_en"],
                "label_ta": r["label_ta"],
                "detail": r["detail"],
                "amount": str(r["amount"]),
                "total": bool(r.get("total")),
            }
            for r in result.lines
        ],
        "order": {
            "number": emp_row["order_no"],
            "department": emp_row["order_dept"],
            "date": emp_row["order_date"],
            "gazette": emp_row["gazette"],
            "effective_from": emp_row["effective_from"],
            "source_url": emp_row["source_url"],
        },
        "da": {
            "statement": emp_row["da_statement"],
            "authority": emp_row["da_authority"],
            "date": emp_row["da_date"],
            "effective_from": emp_row["da_effective"],
            "per_point": emp_row["da_per_point"],
            "points": emp_row["da_points"],
            "monthly": emp_row["da_monthly"],
            "base_points": emp_row["da_base_points"],
            "cpi": emp_row["da_cpi"],
            "source_url": emp_row["da_source_url"],
        },
    }


@app.post("/api/compute")
def api_compute(body: ComputeIn):
    return _build(body)


@app.post("/api/slip")
def api_slip(body: ComputeIn):
    payload = _build(body)
    payload["issued_at"] = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    slip_id, token = db.save_slip(payload, employer=body.employer, transcript=body.transcript)
    return {"url": f"/s/{slip_id}/{token}", "id": slip_id}


@app.get("/s/{slip_id}/{token}")
def get_slip(slip_id: str, token: str):
    row = db.get_slip(slip_id, token)
    if not row:
        raise HTTPException(status_code=404, detail="not found")
    pdf = slip_mod.render_pdf(row)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="kooli-kural-slip-{slip_id}.pdf"',
            "Cache-Control": "private, no-store",
        },
    )


@app.get("/favicon.ico")
def favicon():
    return Response(
        content=(BASE / "static" / "favicon.svg").read_bytes(),
        media_type="image/svg+xml",
    )


@app.get("/health")
def health():
    return JSONResponse({"ok": True, "service": "kooli-kural"})
