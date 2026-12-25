# Plan: When can I take my pension, a plain words SIPP screen

Track: product (PM lens). Master project for the wealth, pension and insurance cluster: the date rule, the
queries and the screen only assume "a customer checks an eligibility date and calls when unsure".

## Who uses it at the company
- **Customer:** a UK SIPP holder, usually in their 50s, opening the pension page to find out when they can take
  money. One reviewer called the SIPP pension-age display "highly misleading" (RESEARCH.md, Trustpilot page 3).
- **Inside Fidelity International:** Global Platform Solutions product and CX teams (own the screen), and the phone
  support team (praised in reviews, and the place confused customers end up).

## The one question
How many pension-age calls per 1,000 SIPP customers who view the pension page would a plain words screen
(date, time left, why, what you can do before, a callback) prevent, and how many agent and customer hours is that?

## Data model (synthetic, fixed seed, labelled synthetic everywhere)
A simulated 4-week A/B test on the pension page.
- `data/sipp_customers.csv`: one row per SIPP customer who viewed the page. customer_id, date_of_birth,
  protected_age (bool), selected_retirement_age, balance_gbp, pending_relief_gbp, arm (today / plain_words),
  view_date.
- `data/calls.csv`: every phone contact by these customers in the period. call_id, customer_id, call_date,
  reason (pension_age, login, transfer, withdrawal, other), channel (phone / callback), wait_minutes,
  handle_minutes.
- Segment comes from the UK minimum pension age rule (55, rising to 57 on 6 April 2028; protected ages keep 55):
  `now` (can take money now), `window` (born 6 Apr 1971 to 5 Apr 1973: 55, but only until 5 Apr 2028),
  `rises_57`, `protected`.
- Call rates by segment and the share of calls the screen prevents are my assumptions, written at the top of
  generate_dataset.py. Scale facts from RESEARCH.md (1.7m UK customers, over £40bn, Trustpilot 4.7 from 7,362
  reviews) are context only.

## Analysis
- SQL (`sql/queries.sql`, Neon): viewers by segment; pension-age calls per 1,000 viewers within 7 days, by arm
  and segment; days from view to call (cumulative share, window function); call reasons with wait and handle
  minutes; agent minutes by arm.
- Python (`sizing.py`): the date rule, the same metrics in pandas (cross-checked against SQL in tests), the
  difference with a 95% interval, agent and customer hours per 10,000 viewers, and the sample size a real A/B
  test would need. Writes `app/sipp.json` for the prototype.
- No AI variant: the date is a rule on the birth date, so a rule beats a model here (see README Decisions).

## Prototype screen
One page. Customer view: a Fidelity-styled phone, "Today's display" against "Plain words", five sample customers
(one per segment plus one already past the date); the plain words screen ends in "Ask for a callback". Team view:
segment chips and a "days after viewing" control that recompute calls per 1,000, the reduction, and agent and
customer hours; a bar chart per segment; call reasons; "Check the numbers".

## Three test scenarios (differ from the main data)
1. **Everyone born before 1966** (all can take money now): the gain should be small, far below the main sample.
2. **The screen has no effect** (effect scale 0): the difference should be near zero and the 95% interval should
   include zero, so the decision rule says "don't ship".
3. **Everyone born 1974 to 1985** (all wait until 57): the gain per 1,000 should be larger than in the main sample.

## Headline number
Pension-age calls within 7 days per 1,000 viewers, today's display against plain words, plus agent hours saved
per 10,000 viewers. The figures come from `sizing.py` and are quoted in README, deck and project.json.
