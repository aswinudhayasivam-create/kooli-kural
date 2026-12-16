# Kooli Kural

A voice-first wage audit for Tamil Nadu.

A worker speaks one note in Tamil or English: the job, the rate they were paid,
and the hours they worked that week. Kooli Kural matches the job to a Tamil Nadu
scheduled employment, a zone and a class of employee, works out the statutory
minimum for the week with overtime at twice the ordinary rate, and issues a dated
one-page rate slip that cites the notification behind the rate and shows any
shortfall.

No account, no sign-in, no payslip.

## What it covers

Two scheduled employments, entered end to end. Not all of them: the rate entry
is the bottleneck, and two that work is worth more than seventy that half work.

### 1. Employment in Shops and Commercial Establishments

- **Notification:** G.O.(2D) No.65, Labour Welfare and Skill Development (J1)
  Department, 20 August 2024.
- **Published:** Tamil Nadu Government Gazette No.37, Part II—Section 2, dated
  11 September 2024, Notification No.II(2)/LWSD/865/2024. In force from
  11 September 2024.
- **Zones:** four. A: all corporations and special grade municipalities.
  B: all other municipalities. C: townships, town panchayats and cantonments.
  D: all other places.
- **Classes:** the fifty general categories of the schedule, plus the special
  categories read off the Gazette (chemists and druggists, hair dressing saloons,
  photo studios, service shops, optical shops, block making). Five rate bands.

### 2. Employment in Security Guards

- **Notification:** G.O.(2D) No.81, Labour Welfare and Skill Development (J1)
  Department, 19 September 2024. In force from 23 October 2024.
- **Zones:** three. A: all municipal corporations. B: all municipalities.
  C: all other areas.
- **Classes:** eight, each with its own rate, from Manager to Security Guard.

### Dearness allowance, both employments

- **Statement:** No.Z3/3459/2026, Commissioner of Labour, Chennai, dated
  18 February 2026, payable with effect from 1 April 2026.
- **Basis:** the average Chennai City consumer price index for calendar year 2025
  is 344 points (base 2001 = 100), which is 183 points above the base of 161 that
  both orders use.
- **Shops:** ₹40.18 a month per point × 183 = ₹7,353 a month.
- **Security guards:** ₹56.00 a month per point × 183 = ₹10,248 a month.
- Both orders provide that the allowance is recalculated on 1 April each year, so
  the 1 April 2026 figures are the ones in force now and the next revision is due
  1 April 2027.

Every figure in `app/rates_data.py` was read off the notification itself. The two
orders were OCR'd from their own PDFs and every rate band was then checked against
the page image. One row in the shops schedule does not follow its band — the hair
dressing saloon and beauty parlour row prints 6675.00 for Zone D where its band
prints 6691.00 — and it is reproduced as printed.

## How a week is computed

| Step | Rule |
| --- | --- |
| Monthly minimum | basic wage for the class and zone + dearness allowance |
| Daily rate | monthly ÷ 26, as both notifications provide in terms |
| Ordinary hourly rate | daily ÷ 8 |
| Normal week | 48 hours |
| Overtime | hours beyond 48, at twice the ordinary rate (Minimum Wages Act, 1948, section 14) |
| Weekly minimum | ordinary hours × hourly rate + overtime hours × hourly rate × 2 |

Hours up to 48 are paid at the ordinary rate, so a worker who worked fewer than 48
hours is owed the pro-rata amount for the hours actually worked.

The eight-hour day and the 48-hour week are the prototype's assumption for both
employments. A particular establishment may run different hours under its own
rules, and a security agency's shifts usually are longer; the slip states the
method it used, so the basis is on the page rather than implied.

The hourly rate is rounded to the paise and the line amounts are worked out from
that rounded figure, so the lines on the slip add up to the total on the slip when
a worker checks it with a calculator.

What the worker was paid is turned into a figure for the week: a daily rate is
multiplied by the days worked, a monthly rate by 12 and divided by 52, an hourly
rate by the hours worked.

## The voice path

The note is captured in the browser with the Web Speech API (`ta-IN` or `en-IN`).
There is no speech service, no API key and no cost; recognition happens in the
browser. The transcript is shown for correction before anything is computed, and
the fields read out of it — employment, class, zone, hours, days, rate, period —
are all editable, because noisy speech is the weak link and a wrong number must
never reach the slip unseen. If the browser has no speech input, or the worker
would rather type, the same box takes typed text.

Reading the note is rule-based, not a language model: every match can be traced to
the words that produced it, the answer is the same every time, and it costs
nothing to run. When a figure is not in the sentence the field comes back empty
rather than guessed.

## The slip

A real one-page PDF, generated with WeasyPrint from HTML, in Tamil and English.
It carries the slip number, the date, the employment, class and zone, the week as
described, the computation line by line, the result, and the citation: the
notification number, date, gazette reference, effective date, and the dearness
allowance statement with its arithmetic. It states on its face that it is a
computation against the cited notification and not legal advice.

Slips are private: the URL carries a random token, the PDF is served `no-store`,
and nothing links to a slip from anywhere else.

## The pattern view

Counts by employer, never names. The employer name a worker types is reduced to a
short code with a per-installation salt before it is stored, so the same employer
groups together across slips without its name being stored or shown. The view
shows how many slips an employer appears in, how many found a shortfall, and the
total shortfall — nothing that identifies a worker.

## What is not here

- Tamil Nadu notifies minimum wages for more than seventy scheduled employments.
  Two are entered.
- Within shops, the remaining special categories of the schedule (electrical
  light and sound services, diagnostic laboratories, chit funds, boarding and
  lodges, furniture, miscellaneous workers) are not entered yet.
- Slips live in SQLite on the instance's disk. On a free host with an ephemeral
  disk they do not survive a restart. The rate tables are rebuilt from
  `app/rates_data.py` on every start, so they always match the source file.
- Speech recognition quality in a noisy shop is not something the code can fix.
  That is why the correction screen exists.

## Running it

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Then open http://127.0.0.1:8000. The database is created on first start at
`data/koolikural.db`; set `DB_PATH` to put it somewhere else.

The Docker image carries the Pango libraries and the Tamil fonts that WeasyPrint
needs:

```bash
docker build -t kooli-kural .
docker run -p 8000:8000 kooli-kural
```

## Tests

```bash
python -m pytest -q
```

22 tests: the rate tables against the printed notifications and an independent
published table, the dearness allowance arithmetic, the computation with and
without overtime, the shortfall and no-shortfall cases, pro-rata part weeks, the
reader on Tamil and English notes, and the HTTP endpoints including the PDF.

`scripts/screens.py` walks the whole flow in a real Chrome at phone width and
writes screenshots: record, correct, compute, slip, rates, pattern.

## Layout

```
app/
  main.py         FastAPI routes
  rates_data.py   the rate tables, with their citations
  compute.py      the rules engine
  matcher.py      reading the note
  db.py           SQLite: rate tables and slips
  slip.py         the PDF
  templates/      index, rates, pattern, slip
  static/         app.css, app.js
tests/test_app.py
scripts/screens.py
```

Built December 2026.
