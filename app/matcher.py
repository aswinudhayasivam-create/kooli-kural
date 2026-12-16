"""Reading what the worker said.

This module does one job: take the transcript of a spoken note in Tamil or
English and pull out the five things the calculator needs, so the correction
screen can show them as editable fields. It never decides anything the worker
cannot see and change.

It is a rule-based reader, not a language model. That is a deliberate choice:
every match can be traced to the words that produced it, the answer is the
same every time, and it costs nothing to run. What it cannot do is guess. If a
figure is not in the sentence, the field comes back empty and the worker fills
it in.
"""

from __future__ import annotations

import re
from decimal import Decimal

from . import rates_data

# --------------------------------------------------------------------------
# Numbers
# --------------------------------------------------------------------------

TA_NUM_WORDS = {
    "பூஜ்யம்": 0, "சுழியம்": 0,
    "ஒன்று": 1, "ஒண்ணு": 1,
    "இரண்டு": 2, "ரெண்டு": 2,
    "மூன்று": 3, "மூணு": 3,
    "நான்கு": 4, "நாலு": 4,
    "ஐந்து": 5, "அஞ்சு": 5,
    "ஆறு": 6,
    "ஏழு": 7,
    "எட்டு": 8,
    "ஒன்பது": 9, "ஒம்பது": 9,
    "பத்து": 10,
    "பதினொன்று": 11, "பதினொன்னு": 11,
    "பன்னிரண்டு": 12, "பன்னெண்டு": 12,
    "பதிமூன்று": 13,
    "பதினான்கு": 14,
    "பதினைந்து": 15,
    "பதினாறு": 16,
    "பதினேழு": 17,
    "பதினெட்டு": 18,
    "பத்தொன்பது": 19,
    "இருபது": 20,
    "முப்பது": 30,
    "நாற்பது": 40,
    "ஐம்பது": 50,
    "அறுபது": 60,
    "எழுபது": 70,
    "எண்பது": 80,
    "தொண்ணூறு": 90,
    "நூறு": 100,
    "இருநூறு": 200,
    "முந்நூறு": 300,
    "நானூறு": 400,
    "ஐந்நூறு": 500,
    "அறுநூறு": 600,
    "எழுநூறு": 700,
    "எண்ணூறு": 800,
    "தொள்ளாயிரம்": 900,
    "ஆயிரம்": 1000, "ஆயிரத்து": 1000,
    "இரண்டாயிரம்": 2000,
    "மூவாயிரம்": 3000,
    "நாலாயிரம்": 4000,
    "ஐயாயிரம்": 5000,
    "பத்தாயிரம்": 10000,
    "பதினைந்தாயிரம்": 15000,
    "இருபதாயிரம்": 20000,
}

# The stem a compound tens number is built on: இருபத்து ஐந்து = 25.
TA_TENS_STEMS = {
    "இருபத்து": 20, "இருபத்தி": 20,
    "முப்பத்து": 30, "முப்பத்தி": 30,
    "நாற்பத்து": 40, "நாற்பத்தி": 40,
    "ஐம்பத்து": 50, "ஐம்பத்தி": 50,
    "அறுபத்து": 60, "அறுபத்தி": 60,
    "எழுபத்து": 70, "எழுபத்தி": 70,
    "எண்பத்து": 80, "எண்பத்தி": 80,
    "தொண்ணூற்று": 90, "தொண்ணூற்றி": 90,
}

EN_UNITS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90,
}
EN_SCALES = {"hundred": 100, "thousand": 1000, "lakh": 100000}

# --------------------------------------------------------------------------
# Units the reader looks for around a number
# --------------------------------------------------------------------------

HOUR_WORDS = ("hour", "hours", "hrs", "hr", "மணி", "மணிநேரம்", "மணிக்கு")
DAY_WORDS = ("day", "days", "நாள்", "நாட்கள்", "நாளைக்கு", "தினம்", "தினமும்")
WEEK_WORDS = ("week", "weeks", "வாரம்", "வாரத்தில்", "வாரத்துல", "வாரத்துக்கு")
MONTH_WORDS = ("month", "months", "மாதம்", "மாசம்", "மாதத்துக்கு")
CURRENCY_WORDS = ("₹", "rs", "rs.", "rupees", "rupee", "ரூ", "ரூ.", "ரூபாய்", "ரூபா", "ரூபாய்,")

# --------------------------------------------------------------------------
# Job words -> the class name printed in the schedule
# --------------------------------------------------------------------------

# (employment code, class name as printed, keywords)
JOB_WORDS = [
    # Security Guards
    ("security", "Security Guard (Male / Female)",
     ("security guard", "security", "செக்யூரிட்டி", "பாதுகாப்பு காவலர்", "பாதுகாப்பு")),
    ("security", "Senior Security Inspector / Security Officer",
     ("security officer", "security inspector", "பாதுகாப்பு அதிகாரி")),
    ("security", "Corporal / Sergeant / Assistant Security Officer",
     ("sergeant", "corporal", "assistant security officer")),
    ("security", "Chief Watchman / Senior Watchman",
     ("head watchman", "chief watchman", "senior watchman", "தலைமைக் காவலர்")),
    # Shops and Commercial Establishments
    ("shops", "Manager", ("manager", "மேலாளர்", "மானேஜர்")),
    ("shops", "Assistant Manager", ("assistant manager", "துணை மேலாளர்")),
    ("shops", "Accountant", ("accountant", "கணக்காளர்")),
    ("shops", "Supervisor", ("supervisor", "மேற்பார்வையாளர்", "சூப்பர்வைசர்")),
    ("shops", "Cashier", ("cashier", "காசாளர்", "கேஷியர்")),
    ("shops", "Clerk", ("clerk", "எழுத்தர்", "கிளார்க்")),
    ("shops", "Salesman", ("salesman", "sales man", "sales girl", "saleswoman",
                           "sales boy", "விற்பனையாளர்")),
    ("shops", "Sales Executive", ("sales executive",)),
    ("shops", "Receptionist", ("receptionist", "வரவேற்பாளர்")),
    ("shops", "Store Keeper", ("store keeper", "storekeeper", "ஸ்டோர் கீப்பர்")),
    ("shops", "Shop Assistant", ("shop assistant", "shop boy", "கடை உதவியாளர்",
                                 "கடையில் உதவி", "கடையில உதவி")),
    ("shops", "Helper", ("helper", "உதவியாளர்", "ஹெல்பர்")),
    ("shops", "Watchman", ("watchman", "காவலாளி", "வாட்ச்மேன்")),
    ("shops", "Driver", ("driver", "ஓட்டுநர்", "டிரைவர்")),
    ("shops", "Peon", ("peon", "பியூன்")),
    ("shops", "Attender", ("attender", "அட்டெண்டர்")),
    ("shops", "Sweeper", ("sweeper", "cleaning", "தூய்மை", "சுத்தம்", "பெருக்கு")),
    ("shops", "Gardener", ("gardener", "தோட்ட")),
    ("shops", "Packer", ("packer", "பேக்கர்", "பொதி")),
    ("shops", "Delivery Boy", ("delivery", "டெலிவரி")),
    ("shops", "Lift Operator", ("lift operator", "லிஃப்ட்")),
    ("shops", "Tradesman", ("tradesman",)),
    ("shops", "Bill Collector", ("bill collector",)),
    ("shops", "Pharmacist", ("pharmacist", "மருந்தாளர்")),
    ("shops", "Beautician", ("beautician", "அழகு நிலையம்")),
    ("shops", "Hair Cutter", ("barber", "hair cutter", "முடி திருத்துபவர்")),
    ("shops", "Photographer", ("photographer", "புகைப்படம்")),
]

# Employment keywords that do not name a class on their own
SHOP_WORDS = ("shop", "கடை", "கடையில்", "கடையில", "store", "மளிகை", "hotel",
              "ஹோட்டல்", "சாப்பாட்டு", "கடைகள்")

# Places that are municipal corporations in Tamil Nadu. A place named here is
# Zone A in both schedules; anything else is left for the worker to choose.
CORPORATIONS = {
    "chennai": "A", "சென்னை": "A",
    "coimbatore": "A", "கோயம்புத்தூர்": "A", "கோவை": "A",
    "madurai": "A", "மதுரை": "A",
    "tiruchirappalli": "A", "trichy": "A", "திருச்சி": "A",
    "salem": "A", "சேலம்": "A",
    "tiruppur": "A", "tirupur": "A", "திருப்பூர்": "A",
    "erode": "A", "ஈரோடு": "A",
    "tirunelveli": "A", "திருநெல்வேலி": "A",
    "thoothukudi": "A", "tuticorin": "A", "தூத்துக்குடி": "A",
    "dindigul": "A", "திண்டுக்கல்": "A",
    "thanjavur": "A", "தஞ்சாவூர்": "A",
    "vellore": "A", "வேலூர்": "A",
    "ranipet": "A", "ராணிப்பேட்டை": "A",
    "hosur": "A", "ஓசூர்": "A",
    "nagercoil": "A", "நாகர்கோவில்": "A",
    "kanchipuram": "A", "kancheepuram": "A", "காஞ்சிபுரம்": "A",
    "karur": "A", "கரூர்": "A",
    "ooty": "A", "udhagamandalam": "A", "உதகமண்டலம்": "A",
    "kumbakonam": "A", "கும்பகோணம்": "A",
    "cuddalore": "A", "கடலூர்": "A",
    "tiruvannamalai": "A", "திருவண்ணாமலை": "A",
    "pudukkottai": "A", "புதுக்கோட்டை": "A",
    "sivakasi": "A", "சிவகாசி": "A",
    "namakkal": "A", "நாமக்கல்": "A",
}


def _tokenise(text: str) -> list[str]:
    return [t for t in re.split(r"[\s,;:.!?()\"'`]+", text.strip()) if t]


def _is_digit(token: str) -> bool:
    return bool(re.fullmatch(r"\d[\d,]*", token))


def _digit_value(token: str) -> Decimal:
    return Decimal(token.replace(",", ""))


def _tamil_value(token: str) -> int | None:
    if token in TA_NUM_WORDS:
        return TA_NUM_WORDS[token]
    return None


def _english_value(tokens: list[str], i: int) -> tuple[int, int] | None:
    """Read an English number starting at tokens[i]. Returns (value, span)."""
    if tokens[i] not in EN_UNITS and tokens[i] not in EN_SCALES:
        return None
    total = 0
    current = 0
    span = 0
    j = i
    while j < len(tokens):
        word = tokens[j]
        if word in EN_UNITS:
            current += EN_UNITS[word]
        elif word in EN_SCALES:
            scale = EN_SCALES[word]
            if scale == 100:
                current = max(current, 1) * scale
            else:
                total += max(current, 1) * scale
                current = 0
        else:
            break
        j += 1
        span += 1
    value = total + current
    if span == 0 or value == 0:
        return None
    return value, span


def find_numbers(text: str) -> list[dict]:
    """Every number in the sentence, with the words around it.

    Each hit carries the tokens that follow it, which is how a number gets
    classified: "400 rupees a day" is a daily rate, "60 hours" is hours.
    """
    tokens = _tokenise(text)
    lower = [t.lower() for t in tokens]
    hits: list[dict] = []
    i = 0
    while i < len(tokens):
        token = lower[i]
        value: Decimal | None = None
        span = 1
        if _is_digit(token):
            value = _digit_value(token)
        elif _tamil_value(token) is not None:
            value = Decimal(_tamil_value(token))
            # இருபத்து ஐந்து = 20 + 5
            if token in TA_TENS_STEMS and i + 1 < len(lower):
                nxt = _tamil_value(lower[i + 1])
                if nxt is not None and 0 < nxt < 10:
                    value = Decimal(TA_TENS_STEMS[token] + nxt)
                    span = 2
            # இரண்டு ஆயிரம் = 2 * 1000
            elif i + 1 < len(lower):
                nxt = _tamil_value(lower[i + 1])
                if nxt is not None and nxt >= 100 and value < nxt:
                    value = value * nxt
                    span = 2
        else:
            got = _english_value(lower, i)
            if got:
                value = Decimal(got[0])
                span = got[1]
        if value is not None:
            before = lower[max(0, i - 3):i]
            after = lower[i + span:i + span + 5]
            hits.append({"value": value, "before": before, "after": after,
                         "raw": " ".join(tokens[i:i + span])})
        i += span
    return hits


VIRAMA = "\u0bcd"


def _skeleton(text: str) -> str:
    """Drop the Tamil virama so a case ending cannot hide a match.

    Spoken Tamil puts endings on nouns: உதவியாளர் becomes உதவியாளரா, கடையில்
    becomes கடையில. Comparing the consonant skeleton of the text with the
    skeleton of the keyword finds both.
    """
    return text.replace(VIRAMA, "")


def _has(words: list[str], needles: tuple[str, ...]) -> bool:
    return any(n in words for n in needles)


def _first_index(words: list[str], needles: tuple[str, ...]) -> int:
    for i, w in enumerate(words):
        if w in needles:
            return i
    return -1


UNIT_GROUPS = (
    ("hour", HOUR_WORDS),
    ("day", DAY_WORDS),
    ("week", WEEK_WORDS),
    ("month", MONTH_WORDS),
)


def _nearest_unit(after: list[str], before: list[str]) -> str | None:
    """The period word closest to the number, on either side of it.

    Tamil puts the period first: நாளைக்கு 400 ரூபாய் is "400 rupees a day".
    English usually puts it after. Whichever is nearest decides.
    """
    best = None
    best_distance = 99
    for name, words in UNIT_GROUPS:
        for i, word in enumerate(after):
            if word in words and i + 1 < best_distance:
                best, best_distance = name, i + 1
        for i, word in enumerate(reversed(before)):
            if word in words and i + 1 < best_distance:
                best, best_distance = name, i + 1
    return best


def _classify(hit: dict) -> str | None:
    """amount-day / amount-week / amount-month / amount-hour / hours /
    hours-per-day / days"""
    after = hit["after"]
    before = hit["before"]
    has_currency = _has(after, CURRENCY_WORDS) or _has(before, CURRENCY_WORDS)
    unit = _nearest_unit(after, before)

    if has_currency:
        return {
            "hour": "amount-hour",
            "day": "amount-day",
            "week": "amount-week",
            "month": "amount-month",
        }.get(unit, "amount-unspecified")

    if unit == "hour":
        # "twelve hours a day" and "நாளைக்கு பன்னிரண்டு மணி" are shift lengths,
        # not the week's total. The day word has to sit right next to the hour
        # word: "48 hours this week, 6 days" is a week, not a shift.
        hour_at = _first_index(after, HOUR_WORDS)
        if hour_at != -1 and _first_index(after[hour_at + 1:hour_at + 3], DAY_WORDS) != -1:
            return "hours-per-day"
        if before and before[-1] in DAY_WORDS:
            return "hours-per-day"
        return "hours"
    if unit == "day":
        return "days"
    if unit == "month":
        return "amount-month"
    if unit == "week":
        return "amount-week"
    return None


def understand(text: str) -> dict:
    """Read a transcript. Returns the fields plus notes on how each was read."""
    raw = (text or "").strip()
    lowered = raw.lower()
    notes: list[str] = []

    hits = find_numbers(raw)
    hours = None
    hours_per_day = None
    days = None
    amount = None
    amount_period = None

    for hit in hits:
        kind = _classify(hit)
        if kind == "hours" and hours is None:
            hours = hit["value"]
        elif kind == "hours-per-day" and hours_per_day is None:
            hours_per_day = hit["value"]
        elif kind == "days" and days is None:
            days = hit["value"]
        elif kind and kind.startswith("amount") and amount is None:
            amount = hit["value"]
            amount_period = {
                "amount-hour": "hour",
                "amount-day": "day",
                "amount-week": "week",
                "amount-month": "month",
                "amount-unspecified": None,
            }[kind]

    if hours is None and hours_per_day is not None and days is not None:
        hours = hours_per_day * days
        notes.append("hours_from_shift")

    if amount is not None and amount_period is None:
        # "400 rupees" with no unit: a shop wage spoken like this is a day
        # rate far more often than anything else, but say so out loud.
        amount_period = "day"
        notes.append("rate_period_guessed")

    # Employment and class
    haystack = _skeleton(lowered) + " " + _skeleton(raw)

    def says(word: str) -> bool:
        return _skeleton(word.lower()) in haystack

    employment_code = "shops"
    if says("security") or says("செக்யூரிட்டி") or says("பாதுகாப்பு"):
        employment_code = "security"
        notes.append("employment_from_words")
    elif any(says(w) for w in SHOP_WORDS):
        notes.append("employment_from_words")

    best = None
    best_len = 0
    for emp_code, class_name, keywords in JOB_WORDS:
        for kw in keywords:
            if says(kw) and len(kw) > best_len:
                best = (emp_code, class_name, kw)
                best_len = len(kw)
    if best:
        if best[0] != employment_code:
            # A job word for the other schedule is stronger evidence than a
            # passing mention of a shop.
            employment_code = best[0]
        job_class = best[1]
        notes.append(f"class_from:{best[2]}")
    else:
        employment = _employment(employment_code)
        job_class = employment["catch_all"]
        notes.append("class_default")

    zone = None
    for word, z in CORPORATIONS.items():
        if says(word):
            zone = z
            notes.append("zone_from_place")
            break

    return {
        "employment": employment_code,
        "job_class": job_class,
        "zone": zone,
        "hours_week": hours,
        "days_worked": days,
        "paid_amount": amount,
        "paid_period": amount_period,
        "notes": notes,
        "transcript": raw,
    }


def _employment(code: str) -> dict:
    for emp in rates_data.EMPLOYMENTS:
        if emp["code"] == code:
            return emp
    raise KeyError(code)
