"""Synthetic data: SIPP customers who viewed the pension page during a simulated 4-week A/B test (today's
display against the plain words screen), and every phone contact they made. Fixed seed, so it reproduces exactly.

NOT Fidelity International data. Scale context only (RESEARCH.md, Trustpilot company page): 1.7 million UK
customers hold over £40 billion, about £23.5k each across all account types. Every rate below is my assumption.
"""
import csv
import math
import random
from datetime import date, timedelta
from pathlib import Path

from pension_age import SEGMENTS, rule

SEED = 42
DATA = Path(__file__).parent / "data"
N = 12_000
START, DAYS = date(2026, 11, 2), 28            # the test ran 2 to 29 Nov 2026
BORN = (date(1956, 1, 1), date(1986, 12, 31))  # viewers aged about 40 to 70, most in their 50s
MODE = date(1971, 6, 1)

# Assumptions (all mine, shown in README and the prototype):
BASE = {"now": .02, "window": .08, "rises_57": .05, "protected": .065}  # chance of a pension-age call in 14 days, today's display
NEAR = 1.4            # times more likely if the access date is under 5 years away
PREVENTS = {"now": .40, "window": .55, "rises_57": .65, "protected": .25}  # share of those calls the plain words screen answers
CALLBACK = .45        # plain words callers who book the callback instead of queueing
DECAY = .72           # chance of calling on day d after viewing is proportional to DECAY**d, d = 0..13
OTHER = {"login": .03, "transfer": .02, "withdrawal": .025, "other": .02}  # other reasons, same in both arms
HANDLE = {"pension_age": 13, "login": 6, "transfer": 11, "withdrawal": 15, "other": 8}  # mean agent minutes
WAIT_MEDIAN = 16      # minutes in the phone queue (reviews mention long queues)


def _day(rng):
    weights = [DECAY ** d for d in range(14)]
    return rng.choices(range(14), weights)[0]


def _wait(rng):
    return round(WAIT_MEDIAN * math.exp(rng.gauss(0, .6)), 1)


def generate(n: int = N, seed: int = SEED, out: Path = DATA, born=BORN, mode=MODE, effect: float = 1.0) -> Path:
    """Write sipp_customers.csv and calls.csv to out. effect scales PREVENTS (0 = the screen changes nothing)."""
    rng = random.Random(seed)
    out.mkdir(exist_ok=True)
    lo, hi = born[0].toordinal(), born[1].toordinal()
    peak = (mode or date.fromordinal((lo + hi) // 2)).toordinal()
    customers, calls = [], []
    for cid in range(1, n + 1):
        dob = date.fromordinal(round(rng.triangular(lo, hi, peak)))
        protected = dob >= date(1973, 4, 6) and rng.random() < .06
        view = START + timedelta(days=rng.randrange(DAYS))
        arm = "plain_words" if rng.random() < .5 else "today"
        seg, start, _ = rule(dob, protected, view)
        assert seg in SEGMENTS, seg
        customers.append([cid, dob, protected, rng.choice([60, 65, 65, 67]), int(round(38_000 * math.exp(rng.gauss(0, .9)), -1)),
                          rng.choice([200, 400, 600, 1000]) if rng.random() < .12 else 0, arm, view, seg, start])

        p = BASE[seg] * (NEAR if start > view and (start - view).days < 5 * 365 else 1)
        if arm == "plain_words":
            p *= 1 - PREVENTS[seg] * effect
        if rng.random() < p:
            callback = arm == "plain_words" and rng.random() < CALLBACK
            calls.append([cid, view + timedelta(days=_day(rng)), "pension_age", "callback" if callback else "phone",
                          0 if callback else _wait(rng), round(max(3, rng.gauss(HANDLE["pension_age"], 4)), 1)])
        for reason, rate in OTHER.items():
            if rng.random() < rate * (2 if reason == "withdrawal" and seg == "now" else 1):
                calls.append([cid, START + timedelta(days=rng.randrange(DAYS + 14)), reason, "phone", _wait(rng),
                              round(max(2, rng.gauss(HANDLE[reason], 3)), 1)])

    calls.sort(key=lambda c: (c[1], c[0]))
    path = out / "sipp_customers.csv"
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["customer_id", "date_of_birth", "protected_age", "selected_retirement_age", "balance_gbp",
                    "pending_relief_gbp", "arm", "view_date", "segment", "access_date"])
        w.writerows(customers)
    with (out / "calls.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["call_id", "customer_id", "call_date", "reason", "channel", "wait_minutes", "handle_minutes"])
        w.writerows([i, *c] for i, c in enumerate(calls, 1))
    return path


if __name__ == "__main__":
    print(f"wrote {generate()} and calls.csv")
