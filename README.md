# 60% fewer pension-age calls with a plain words SIPP date screen

An independent project on **Fidelity International**, built with public information by Aditya Gupta, B.Tech, NSUT.
It is not affiliated with or endorsed by Fidelity International.

**Live prototype:** https://fidelity-international-when-can-i-t.vercel.app  |  **Deck:** [report/report.pdf](report/report.pdf)

> Synthetic data: 12,000 simulated SIPP customers and their calls, shaped to public facts. Findings are
> illustrative, not the company's real numbers.

## Problem

Fidelity International's 1.7 million UK customers hold over £40 billion in ISAs, investment accounts and
pensions, and rate it 4.7 on Trustpilot from 7,362 reviews, mostly for patient phone support
([Trustpilot](https://www.trustpilot.com/review/www.fidelity.co.uk)). The weak spot is the screens: one reviewer
called a SIPP pension-age display "highly misleading" and said "the account display remains misleading", and
Trustpilot's summary notes long phone queues and difficulty navigating online accounts
([Trustpilot, page 3](https://www.trustpilot.com/review/www.fidelity.co.uk?page=3)). A customer who can't read their
own date from the page phones, waits, and has an agent work it out for them.

## The customer

A SIPP holder in their 50s who opens the pension page to answer one question: when can I take money?

1. Opens the pension page.
2. Sees a pension age and a retirement age. Neither says "your date".
3. Can't tell which applies. The right answer depends on their birth date and on a rule that changes in 2028.
4. Phones, and waits in the queue (16 minutes median in my sample).
5. An agent reads the rule out.

It hurts most for people born between 7 April 1971 and 5 April 1973: they can take money at 55, but only until
5 April 2028, after which they wait until 57. In my sample that group is 1 in 8 viewers and calls five times as
often as people already past their date.

> "highly misleading" ... "the account display remains misleading"
> ([Trustpilot reviewer, page 3](https://www.trustpilot.com/review/www.fidelity.co.uk?page=3))

## Findings

1. **40.6 to 16.4** pension-age calls within 7 days per 1,000 viewers, today's display against plain words: 60%
   fewer (difference 24.2, 95% interval 18.3 to 30.2), in a simulated A/B test of 5,954 against 6,046 viewers.
2. **56.5 agent hours** saved and **165 customer hours** spared (queue and call) per 10,000 viewers. Half of the
   plain words callers who still called (50 of 99) booked a callback instead of queueing.
3. **The 1971 to 1973 window group calls most**: 110.3 per 1,000 on today's display, against 21.9 for customers
   already past their date. "Rises to 57" is the biggest group (36.5% of viewers) at 42.8.
4. **92.4% of pension-age calls come within 7 days of viewing**, 30.2% the same day, so a 7-day window catches
   almost all of the effect.
5. **The protected-age group (238 viewers) is too small to tell**: 52.2 against 73.2, a noisy reading from about
   15 calls. These customers need the callback most, because the platform may not know their protection.

The size of the drop mirrors the share of calls I assumed the screen prevents in each group (generate_dataset.py).
What the project shows is the method: the date rule, the queries and the readout a real test would produce.

## Recommendations

1. **Replace the pension-age display with the plain words screen** (owner: Global Platform Solutions product,
   with CX). Expected impact in my sample: 60% fewer pension-age calls. Test: a 50/50 A/B test on the pension page
   for 4 weeks, about 8,371 viewers per arm to detect a 20% drop at a 4% baseline; ship if the whole 95% interval
   is a reduction.
2. **Show the 2028 window first to customers born 7 April 1971 to 5 April 1973** (owner: product). It is the group
   with the most calls per viewer. Test: the same A/B test, read per group.
3. **Keep a visible "Ask for a callback"** (owner: phone support lead). It protects the human support customers
   praise and turns queue time into a booked slot. Test: callbacks booked and callback outcomes as a guardrail.

## Product thinking

- **Why this first:** it fixes one high-anxiety moment with words and layout, not a platform rebuild. The date
  rule is a few lines (`pension_age.py`).
- **Success metric:** share of SIPP customers who view the page and don't call about pension age within 7 days.
- **Guardrail:** callbacks and complaints that end in "the date on screen was wrong" stay at zero.
- **Smallest version worth shipping:** the date, the time left, why, what you can do before it, what the balance
  includes, and the callback. No assistant, no projections.
- **Trade-off:** simpler wording must still be legally exact, so compliance reviews every sentence. That slows the
  first release; a wrong plain sentence is worse than a confusing accurate one.
- **What to test next:** the wording of the window warning, and whether showing the time left ("8 years 8 months
  to go") reduces or adds anxiety.

## SQL queries

All in [sql/queries.sql](sql/queries.sql), run on Neon Postgres by `helpers.py`.

| Query | Purpose | Rows |
|---|---|---|
| `viewers_by_segment` | Viewers by the rule that sets their date, with share (window function) | 4 |
| `pension_calls_per_1000` | The headline: pension-age calls within 7 days per 1,000 viewers, by arm | 2 |
| `calls_by_segment` | The same rate per group, both arms, and % fewer | 4 |
| `days_to_call` | Days from view to call, running share and LAG (why 7 days) | 13 |
| `call_reasons` | Calls by reason with wait and agent minutes, ranked | 5 |
| `minutes_per_1000` | Agent and customer minutes on pension-age calls per 1,000 viewers | 2 |

`sizing.py` computes the same numbers in pandas, adds the 95% interval, hours per 10,000 viewers and the A/B
sample size, and writes `app/sipp.json` for the prototype. A test checks the SQL and pandas agree.

## Walkthrough

Open the prototype (or `app/index.html` through a local server). "Guide me" walks the same steps.

1. Customer view, "Plain words", sample customer born July 1978: the phone says "From 25 July 2035", "8 years
   8 months to go", and why 57 applies. Tap "Ask for a callback", then "Book callback": a booked slot, no queue.
2. Tap "Today's display": the same customer sees "Normal minimum pension age 55", a retirement age of 65 and a
   retirement date. Tap "Help", then "Call us": a 16-minute queue.
3. Pick other sample customers: one already past the date, two in the 1971 to 1973 window (open and not yet open),
   one with a protected age.
4. Flip to the Fidelity International team view. Untick groups or change "Count pension-age calls within" to 1, 3,
   7 or 14 days: the rates, % fewer, agent hours and customer hours recompute, and so do the bars.
5. "Check the numbers" links each figure to its SQL lines and CSV file.

## Tested with

`python -m pytest -q` (19 tests). The date rule is pinned at its edges: born 6 April 1971 (57 on the change day,
no gap), 7 April 1971 (window), 5 April 1973 (a one-day window), 6 April 1973 (57), a 29 February birthday with a
protected age (1 March), and a window customer after the change. Three scenarios that differ from the main data:

| Scenario | Today | Plain words | Fewer per 1,000 (95% interval) | Decision rule |
|---|---|---|---|---|
| Everyone born before 1966 (all past the date) | 17.9 | 12.5 | 5.5 (1.1 to 9.8) | small gain, far below the main 24.2 |
| The screen changes nothing (effect 0) | 40.8 | 39.1 | 1.7 (-5.3 to 8.7) | interval includes zero: don't ship |
| Everyone born 1974 to 1985 (all wait for 57) | 47.5 | 17.7 | 29.8 (23.4 to 36.1) | ship, larger than the main sample |

Other tests: the data reproduces from the seed, every query returns rows on Neon, SQL matches pandas, and
`app/sipp.json` matches a fresh run of `sizing.py`.

## How I used AI and how I checked it

Claude (an AI assistant) wrote the first drafts of the generator, the queries, `sizing.py`, the prototype and this
README from my plan. I checked by hand: the date rule against the edge birth dates in the tests, every headline
figure against the query output, and the prototype's 7-day numbers against `sizing.py` (a test does this too).
One correction: the first draft of the date rule labelled anyone still waiting for 55 without protection as
"rises to 57", which is wrong for people who turn 57 before April 2028 (none are in a 2026 sample, so no number
moved, but the label would have been wrong for an earlier date). It now has its own label. I also kept the rule in
one file (`pension_age.py`) and store its result in the CSV rather than recomputing it in SQL, because Postgres
date arithmetic puts a 29 February birthday on 28 February where the rule uses 1 March.

## Decisions

- **No AI variant.** The access date is a rule on the birth date, so a rule is exact and an AI is not. There was
  no saved AI output to show either. The Freya-style assistant is listed as the next step.
- **Today's display is reconstructed** from the review wording ("pension age" display), not copied from the app;
  it is labelled that way in the prototype and deck.
- **The UK minimum pension age rule** (55, rising to 57 on 6 April 2028, protected ages, the 1971 to 1973 window)
  is general public knowledge, not from RESEARCH.md. It is in one file for compliance to check.
- **A simulated A/B test** rather than a before/after: it gives the readout a real test would produce.
- **Headline in calls per 1,000 viewers**, not scaled to 1.7 million customers: the SIPP share and page views are not
  public, and scaling would invent them.
- **Font:** Figtree (the design master default). With no web access I couldn't read the font on Fidelity
  International's site. Accent: Fidelity blue, sampled from the logo.

## Limitations

- Synthetic data: call rates, the share of calls the screen prevents, wait and handle times are all my
  assumptions. Real numbers will differ, and the size of the drop follows the assumed effect.
- No phone walk-through was possible (no account), so the journey comes from Trustpilot review themes in
  RESEARCH.md, and "today's display" is a reconstruction, not a screen from the app.
- The review is one customer's account; I don't know how many customers misread the page.
- The protected-age group is small (238 viewers), so its result is noise.
- The pension age rule wording needs compliance review before any real use.

## Reproduce

Needs a Postgres connection string in `.env` as `DATABASE_URL` (a free Neon database works).

```bash
pip install -r requirements.txt
python generate_dataset.py      # writes data/*.csv (fixed seed)
python helpers.py               # loads the CSVs into Postgres and runs every query in sql/queries.sql
python sizing.py                # prints the headline and writes app/sipp.json
python -m pytest -q
```
