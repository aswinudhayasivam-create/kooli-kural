"""The rules engine: one week of work in, the statutory minimum out.

The rules, and where each comes from:

  monthly minimum = basic monthly wage (the notification's schedule)
                  + dearness allowance (the Commissioner's statement)
  daily rate      = monthly / 26
                    Both orders say so in terms: "To arrive at daily rates of
                    wages, the monthly wages shall be divided by 26."
  hourly rate     = daily / 8
                    The normal working day under both the Tamil Nadu Shops and
                    Establishments Act, 1947 and the Factories Act, 1948 is
                    eight hours.
  normal week     = 48 hours
  overtime        = hours beyond 48, at twice the ordinary rate
                    Minimum Wages Act, 1948, section 14: where an employee
                    whose minimum rate is fixed works more than the normal
                    working day, the employer must pay overtime at not less
                    than twice the ordinary rate of wages.

Hours up to 48 are paid at the ordinary hourly rate, so a worker who worked
fewer than 48 hours is owed the pro-rata amount for the hours actually worked.

Every displayed amount is rounded to the paise before it is added up, so the
lines on the slip add to the total on the slip.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP

PAISE = Decimal("0.01")

DAYS_IN_MONTH = Decimal(26)
HOURS_IN_DAY = Decimal(8)
NORMAL_WEEK_HOURS = Decimal(48)
OVERTIME_RATE = Decimal(2)

PAID_PERIODS = ("day", "week", "month", "hour")


def money(value: Decimal) -> Decimal:
    return Decimal(value).quantize(PAISE, rounding=ROUND_HALF_UP)


def paid_weekly(amount: Decimal, period: str, hours: Decimal, days: Decimal) -> Decimal:
    """Turn what the worker was paid into a figure for the week."""
    if period == "day":
        return money(amount * days)
    if period == "week":
        return money(amount)
    if period == "month":
        # 12 months over 52 weeks
        return money(amount * Decimal(12) / Decimal(52))
    if period == "hour":
        return money(amount * hours)
    raise ValueError(f"unknown paid period: {period}")


@dataclass
class Computation:
    basic_monthly: Decimal
    da_monthly: Decimal
    monthly_minimum: Decimal
    daily_rate: Decimal
    hourly_rate: Decimal
    hours_week: Decimal
    days_worked: Decimal
    ordinary_hours: Decimal
    overtime_hours: Decimal
    ordinary_amount: Decimal
    overtime_amount: Decimal
    weekly_minimum: Decimal
    paid_amount: Decimal
    paid_period: str
    paid_weekly: Decimal
    shortfall: Decimal
    lines: list = field(default_factory=list)

    @property
    def has_shortfall(self) -> bool:
        return self.shortfall > 0


def compute_week(
    *,
    basic_monthly: Decimal,
    da_monthly: Decimal,
    hours_week: Decimal,
    days_worked: Decimal,
    paid_amount: Decimal,
    paid_period: str,
) -> Computation:
    if hours_week < 0 or hours_week > 168:
        raise ValueError("hours_week must be between 0 and 168")
    if days_worked < 0 or days_worked > 7:
        raise ValueError("days_worked must be between 0 and 7")
    if paid_period not in PAID_PERIODS:
        raise ValueError(f"unknown paid period: {paid_period}")
    if paid_amount < 0:
        raise ValueError("paid_amount cannot be negative")

    basic = money(basic_monthly)
    da = money(da_monthly)
    monthly = basic + da
    daily = monthly / DAYS_IN_MONTH
    # The hourly rate is rounded to the paise and the line amounts are worked
    # out from that rounded figure, so the lines on the slip add up to the
    # total on the slip when a worker checks it with a calculator.
    hourly = money(daily / HOURS_IN_DAY)

    ordinary_hours = min(hours_week, NORMAL_WEEK_HOURS)
    overtime_hours = max(Decimal(0), hours_week - NORMAL_WEEK_HOURS)

    ordinary_amount = money(ordinary_hours * hourly)
    overtime_amount = money(overtime_hours * hourly * OVERTIME_RATE)
    weekly_minimum = ordinary_amount + overtime_amount

    paid = paid_weekly(paid_amount, paid_period, hours_week, days_worked)
    shortfall = weekly_minimum - paid
    if shortfall < 0:
        shortfall = Decimal("0.00")

    c = Computation(
        basic_monthly=basic,
        da_monthly=da,
        monthly_minimum=monthly,
        daily_rate=money(daily),
        hourly_rate=money(hourly),
        hours_week=hours_week,
        days_worked=days_worked,
        ordinary_hours=ordinary_hours,
        overtime_hours=overtime_hours,
        ordinary_amount=ordinary_amount,
        overtime_amount=overtime_amount,
        weekly_minimum=weekly_minimum,
        paid_amount=money(paid_amount),
        paid_period=paid_period,
        paid_weekly=paid,
        shortfall=money(shortfall),
    )
    c.lines = _lines(c)
    return c


def _lines(c: Computation) -> list[dict]:
    """The computation as the slip shows it, one row per step."""
    rows = [
        {
            "label_en": "Basic wage, one month",
            "label_ta": "அடிப்படை ஊதியம், ஒரு மாதம்",
            "detail": "as fixed by the notification",
            "amount": c.basic_monthly,
        },
        {
            "label_en": "Dearness allowance, one month",
            "label_ta": "அகவிலைப்படி, ஒரு மாதம்",
            "detail": "as fixed by the Commissioner's statement",
            "amount": c.da_monthly,
        },
        {
            "label_en": "Statutory minimum, one month",
            "label_ta": "சட்டப்படி குறைந்தபட்சம், ஒரு மாதம்",
            "detail": "basic + dearness allowance",
            "amount": c.monthly_minimum,
        },
        {
            "label_en": "Daily rate",
            "label_ta": "ஒரு நாள் ஊதியம்",
            "detail": "monthly ÷ 26",
            "amount": c.daily_rate,
        },
        {
            "label_en": "Ordinary hourly rate",
            "label_ta": "சாதாரண மணி ஊதியம்",
            "detail": "daily ÷ 8",
            "amount": c.hourly_rate,
        },
        {
            "label_en": f"Ordinary hours, {_num(c.ordinary_hours)} of {_num(c.hours_week)}",
            "label_ta": f"சாதாரண மணி நேரம், {_num(c.hours_week)}-ல் {_num(c.ordinary_hours)}",
            "detail": f"{_num(c.ordinary_hours)} h × {c.hourly_rate}",
            "amount": c.ordinary_amount,
        },
    ]
    if c.overtime_hours > 0:
        rows.append(
            {
                "label_en": f"Overtime hours, {_num(c.overtime_hours)}",
                "label_ta": f"மேலதிக நேரம், {_num(c.overtime_hours)} மணி",
                "detail": f"{_num(c.overtime_hours)} h × {c.hourly_rate} × 2",
                "amount": c.overtime_amount,
            }
        )
    rows.append(
        {
            "label_en": "Statutory minimum, this week",
            "label_ta": "சட்டப்படி குறைந்தபட்சம், இந்த வாரம்",
            "detail": "ordinary + overtime",
            "amount": c.weekly_minimum,
            "total": True,
        }
    )
    return rows


def _num(value: Decimal) -> str:
    """Trim a Decimal to the way a person writes it: 60, not 60.00."""
    if value == value.to_integral_value():
        return str(int(value))
    return str(value.normalize())
