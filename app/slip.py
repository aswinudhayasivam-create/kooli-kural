"""The one-page rate slip, as a real PDF."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from weasyprint import HTML

TEMPLATES = Path(__file__).parent / "templates"

_env = Environment(
    loader=FileSystemLoader(str(TEMPLATES)),
    autoescape=select_autoescape(["html"]),
)


def _money(value) -> str:
    """12345.6 -> 12,345.60 (Indian grouping: 12,345.60; 1,23,456.00)."""
    from decimal import Decimal

    d = Decimal(str(value)).quantize(Decimal("0.01"))
    negative = d < 0
    whole, _, frac = f"{abs(d):.2f}".partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        whole = ",".join(parts + [tail])
    out = f"{whole}.{frac}"
    return ("-" if negative else "") + out


def _num(value) -> str:
    """60 not 60.0; 7.5 stays 7.5."""
    try:
        d = Decimal(str(value))
    except Exception:
        return str(value)
    if d == d.to_integral_value():
        return str(int(d))
    return str(d.normalize())


def _date(iso: str) -> str:
    try:
        dt = datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return str(iso)
    return f"{dt.day} {dt.strftime('%B %Y')}"


def render_pdf(slip: dict) -> bytes:
    payload = slip["payload"]
    template = _env.get_template("slip.html")
    html = template.render(
        slip=slip,
        p=payload,
        money=_money,
        num=_num,
        date=_date,
        shortfall=slip["shortfall"],
        has_shortfall=float(slip["shortfall"]) > 0,
    )
    return HTML(string=html, base_url=str(TEMPLATES)).write_pdf()
