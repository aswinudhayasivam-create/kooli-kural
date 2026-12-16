"""Statutory minimum wage data for Kooli Kural.

Every figure in this file is copied from the Tamil Nadu notification named on
the employment record it belongs to, or from the Commissioner of Labour's
dearness allowance statement named there. Nothing is estimated, interpolated
or rounded up. Where a figure could not be read off the notification, it is
not here.

Two scheduled employments are entered:

  shops     Employment in Shops and Commercial Establishments
            G.O.(2D) No.65, Labour Welfare and Skill Development (J1)
            Department, 20 August 2024. Published in the Tamil Nadu
            Government Gazette No.37, Part II--Section 2, dated 11 September
            2024, Notification No.II(2)/LWSD/865/2024. In force from
            11 September 2024. Four zones, five rate bands.

  security  Employment in Security Guards
            G.O.(2D) No.81, Labour Welfare and Skill Development (J1)
            Department, 19 September 2024. In force from the date of its
            publication in the Gazette, 23 October 2024. Three zones, eight
            classes, each with its own rate.

The dearness allowance for both comes from the Statement of the Commissioner
of Labour, Chennai, reference Z3/3459/2026, dated 18 February 2026, which
fixes the allowance payable with effect from 1 April 2026 on the average
Chennai City consumer price index for calendar year 2025 (344 points, base
2001 = 100). The 2025 average is 183 points above the base of 161 used by
both orders. Both orders provide that the allowance is recalculated on the
first of April each year.
"""

from __future__ import annotations

from decimal import Decimal

# --------------------------------------------------------------------------
# Shops and Commercial Establishments
# --------------------------------------------------------------------------

SHOPS_BANDS = {
    "I": {"A": "7390.00", "B": "7328.00", "C": "7264.00", "D": "7214.00"},
    "II": {"A": "6880.00", "B": "6815.00", "C": "6753.00", "D": "6691.00"},
    "III": {"A": "6829.00", "B": "6753.00", "C": "6680.00", "D": "6619.00"},
    "IV": {"A": "6767.00", "B": "6691.00", "C": "6619.00", "D": "6553.00"},
    "V": {"A": "6691.00", "B": "6619.00", "C": "6541.00", "D": "6470.00"},
}

# (English class name as printed in the schedule, Tamil gloss where the
#  statutory term has a settled Tamil name, band)
SHOPS_CLASSES = [
    # I. General categories
    ("Manager", "மேலாளர்", "I"),
    ("Sales Manager", "விற்பனை மேலாளர்", "I"),
    ("Field Officer", "", "I"),
    ("Development Officer", "", "I"),
    ("Office Incharge", "", "I"),
    ("Assistant Manager", "துணை மேலாளர்", "II"),
    ("Accountant", "கணக்காளர்", "II"),
    ("Supervisor", "மேற்பார்வையாளர்", "II"),
    ("Sales Executive", "", "II"),
    ("Purchaser", "", "II"),
    ("Store Keeper", "இருப்புக் காப்பாளர்", "II"),
    ("Agent", "", "II"),
    ("Sales Promotion Employees", "", "II"),
    ("Cashier", "காசாளர்", "III"),
    ("Clerk", "எழுத்தர்", "III"),
    ("Typist-cum-Clerk", "", "III"),
    ("Typist", "தட்டச்சர்", "III"),
    ("Stenographer", "", "III"),
    ("Salesman", "விற்பனையாளர்", "III"),
    ("Sales Representative", "", "III"),
    ("Auction Bidder", "", "III"),
    ("Tradesman", "", "III"),
    ("Bill Writer", "", "III"),
    ("Bill Collector", "", "IV"),
    ("Booking Clerk", "", "IV"),
    ("Bill Clerk", "", "IV"),
    ("Godown Keeper", "", "IV"),
    ("Assistant Salesman", "", "IV"),
    ("Godown Incharge", "", "IV"),
    ("Accounts Assistant", "", "IV"),
    ("Receptionist", "வரவேற்பாளர்", "IV"),
    ("Lineman", "", "IV"),
    ("Tally Clerk", "", "IV"),
    ("Security Guard", "பாதுகாப்புக் காவலர்", "V"),
    ("Weighman", "", "V"),
    ("Driver", "ஓட்டுநர்", "V"),
    ("Peon", "அலுவலக உதவியாளர்", "V"),
    ("Watchman", "காவலாளி", "V"),
    ("Shop Assistant", "கடை உதவியாளர்", "V"),
    ("Helper", "உதவியாளர்", "V"),
    ("Packer", "", "V"),
    ("Attender", "பணியாளர்", "V"),
    ("Delivery Boy", "", "V"),
    ("Messenger", "", "V"),
    ("Lift Operator", "லிஃப்ட் இயக்குபவர்", "V"),
    ("Shop Boy", "", "V"),
    ("Water Boy", "", "V"),
    ("Sweeper", "தூய்மைப் பணியாளர்", "V"),
    ("Gardener", "தோட்டப் பணியாளர்", "V"),
    ("Scavenger", "", "V"),
    # II. Special categories (the classes entered so far; see NOTE below)
    ("Pharmacist", "", "I"),
    ("Chemist", "", "III"),
    ("Compounder", "", "III"),
    ("Hair Dresser", "", "II"),
    ("Hair Cutter", "", "II"),
    ("Beautician", "", "II"),
    ("Photographer", "", "III"),
    ("Photo Artist", "", "III"),
    ("Assistant Photo Artist", "", "IV"),
    ("Assistant Photographer", "", "IV"),
    ("Watch Mechanic", "", "II"),
    ("Radio Mechanic / Repairer", "", "II"),
    ("Audio & Video Mechanic / Repairer", "", "II"),
    ("Bicycle Fitter", "", "V"),
    ("Optical Mechanic / Grinder Purchaser", "", "II"),
    ("Refractionary Man", "", "II"),
    ("Engraver", "", "II"),
    ("Block Maker", "", "II"),
    ("Assistant Engraver", "", "IV"),
]

# The schedule prints one figure that does not follow its band: the hair
# dressing saloon and beauty parlour row reads 6880.00 / 6815.00 / 6753.00 /
# 6675.00 in the Gazette. It is reproduced as printed.
SHOPS_CLASS_ZONE_OVERRIDE = {
    "Hair Dresser": {"D": "6675.00"},
    "Hair Cutter": {"D": "6675.00"},
    "Beautician": {"D": "6675.00"},
}

SHOPS = {
    "code": "shops",
    "name_en": "Shops and Commercial Establishments",
    "name_ta": "கடைகள் மற்றும் வணிக நிறுவனங்கள்",
    "short_en": "Shop",
    "short_ta": "கடை",
    "order": {
        "number": "G.O.(2D) No.65",
        "department": "Labour Welfare and Skill Development (J1) Department",
        "date": "2024-08-20",
        "gazette": (
            "Tamil Nadu Government Gazette No.37, Part II—Section 2, "
            "dated 11 September 2024, Notification No.II(2)/LWSD/865/2024"
        ),
        "effective_from": "2024-09-11",
        "source_url": "https://stationeryprinting.tn.gov.in/gazette/2024/37_II_2_2024.pdf",
    },
    "da": {
        "statement": "Z3/3459/2026",
        "authority": "Commissioner of Labour, Chennai",
        "date": "2026-02-18",
        "effective_from": "2026-04-01",
        "per_point": "40.18",
        "points": 183,
        "monthly": "7353.00",
        "base_points": 161,
        "cpi": "average Chennai City consumer price index for calendar year 2025 = 344 points (base 2001 = 100)",
        "source_url": "https://labour.tn.gov.in/",
    },
    "zones": [
        ("A", "Zone – A", "All Corporations and Special Grade Municipalities"),
        ("B", "Zone – B", "All Municipalities other than Special Grade Municipalities"),
        ("C", "Zone – C", "All Townships, Town Panchayats and Cantonments"),
        ("D", "Zone – D", "All places other than those in Zones A, B and C"),
    ],
    "bands": SHOPS_BANDS,
    "classes": SHOPS_CLASSES,
    "class_zone_override": SHOPS_CLASS_ZONE_OVERRIDE,
    "catch_all": "Shop Assistant",
}

# --------------------------------------------------------------------------
# Security Guards
# --------------------------------------------------------------------------

# Each class carries its own rate in this schedule, so each is its own band.
SECURITY_BANDS = {
    "1": {"A": "17428.00", "B": "16104.00", "C": "13892.00"},
    "2": {"A": "16104.00", "B": "15220.00", "C": "13008.00"},
    "3": {"A": "13008.00", "B": "12123.00", "C": "10799.00"},
    "4": {"A": "10799.00", "B": "10355.00", "C": "9471.00"},
    "5": {"A": "16104.00", "B": "15220.00", "C": "13008.00"},
    "6": {"A": "14336.00", "B": "13452.00", "C": "12567.00"},
    "7": {"A": "12567.00", "B": "11683.00", "C": "10799.00"},
    "8": {"A": "9915.00", "B": "9471.00", "C": "9031.00"},
}

SECURITY_CLASSES = [
    ("Manager", "மேலாளர்", "1"),
    ("Assistant Manager", "துணை மேலாளர்", "2"),
    ("Supervisor", "மேற்பார்வையாளர்", "3"),
    ("Helper", "உதவியாளர்", "4"),
    ("Senior Security Inspector / Security Officer", "முதுநிலை பாதுகாப்பு அதிகாரி", "5"),
    ("Corporal / Sergeant / Assistant Security Officer", "", "6"),
    ("Chief Watchman / Senior Watchman", "தலைமைக் காவலர்", "7"),
    ("Security Guard (Male / Female)", "பாதுகாப்புக் காவலர்", "8"),
]

SECURITY = {
    "code": "security",
    "name_en": "Security Guards",
    "name_ta": "பாதுகாப்புக் காவலர் பணி",
    "short_en": "Security",
    "short_ta": "பாதுகாப்பு",
    "order": {
        "number": "G.O.(2D) No.81",
        "department": "Labour Welfare and Skill Development (J1) Department",
        "date": "2024-09-19",
        "gazette": (
            "Notification published in the Tamil Nadu Government Gazette under "
            "section 5(2) of the Minimum Wages Act, 1948"
        ),
        "effective_from": "2024-10-23",
        "source_url": "https://labour.tn.gov.in/pdf/GO/GO_81_Security_guards.pdf",
    },
    "da": {
        "statement": "Z3/3459/2026",
        "authority": "Commissioner of Labour, Chennai",
        "date": "2026-02-18",
        "effective_from": "2026-04-01",
        "per_point": "56.00",
        "points": 183,
        "monthly": "10248.00",
        "base_points": 161,
        "cpi": "average Chennai City consumer price index for calendar year 2025 = 344 points (base 2001 = 100)",
        "source_url": "https://labour.tn.gov.in/",
    },
    "zones": [
        ("A", "Zone – A", "All Municipal Corporations"),
        ("B", "Zone – B", "All types of Municipalities"),
        ("C", "Zone – C", "All areas other than those in Zones A and B"),
    ],
    "bands": SECURITY_BANDS,
    "classes": SECURITY_CLASSES,
    "class_zone_override": {},
    "catch_all": "Security Guard (Male / Female)",
}

EMPLOYMENTS = [SHOPS, SECURITY]


def rate_for(employment: dict, class_name: str, zone: str) -> Decimal:
    """The basic monthly wage for a class in a zone, as printed."""
    band = None
    for name, _ta, band_key in employment["classes"]:
        if name == class_name:
            band = band_key
            break
    if band is None:
        raise KeyError(f"{class_name} is not in {employment['code']}")
    override = employment["class_zone_override"].get(class_name, {})
    if zone in override:
        return Decimal(override[zone])
    return Decimal(employment["bands"][band][zone])


def da_monthly(employment: dict) -> Decimal:
    return Decimal(employment["da"]["monthly"])


def total_monthly(employment: dict, class_name: str, zone: str) -> Decimal:
    return rate_for(employment, class_name, zone) + da_monthly(employment)
