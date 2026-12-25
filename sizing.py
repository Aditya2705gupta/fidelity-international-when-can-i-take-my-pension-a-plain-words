"""Sizing for the plain words pension screen, in pandas on data/*.csv (tests check the SQL on Neon agrees):
pension-age calls within N days per 1,000 viewers by arm, the gap with a 95% interval, agent and customer hours
per 10,000 viewers, and the sample size a real A/B test needs. `python sizing.py` writes app/sipp.json."""
import json
import math
from pathlib import Path

import pandas as pd

from pension_age import SEGMENTS, birthday, rule, time_left

ROOT = Path(__file__).parent


def frames(data: Path = ROOT / "data") -> tuple[pd.DataFrame, pd.DataFrame]:
    cust = pd.read_csv(data / "sipp_customers.csv", parse_dates=["date_of_birth", "view_date", "access_date"])
    calls = pd.read_csv(data / "calls.csv", parse_dates=["call_date"])
    return cust, calls


def pension_calls(cust: pd.DataFrame, calls: pd.DataFrame) -> pd.DataFrame:
    """Pension-age calls with the arm, segment and day after viewing (0 = same day)."""
    k = calls[calls.reason == "pension_age"].merge(cust[["customer_id", "arm", "segment", "view_date"]], on="customer_id")
    return k.assign(day=(k.call_date - k.view_date).dt.days)


def metrics(cust: pd.DataFrame, calls: pd.DataFrame, days: int = 7, segments=None) -> dict:
    if segments:
        cust = cust[cust.segment.isin(segments)]
    k = pension_calls(cust, calls)
    k = k[k.day.between(0, days - 1)]
    out = {}
    for arm in ("today", "plain_words"):
        n, a = int((cust.arm == arm).sum()), k[k.arm == arm]
        out[arm] = {"viewers": n, "calls": len(a), "callbacks": int((a.channel == "callback").sum()),
                    "per_1000": 1000 * len(a) / n, "agent_min_per_1000": 1000 * a.handle_minutes.sum() / n,
                    "customer_min_per_1000": 1000 * (a.handle_minutes + a.wait_minutes).sum() / n}
    t, p = out["today"], out["plain_words"]
    p0, p1 = t["calls"] / t["viewers"], p["calls"] / p["viewers"]
    se = math.sqrt(p0 * (1 - p0) / t["viewers"] + p1 * (1 - p1) / p["viewers"])
    out["fewer_per_1000"] = t["per_1000"] - p["per_1000"]
    out["ci95_per_1000"] = [1000 * (p0 - p1 - 1.96 * se), 1000 * (p0 - p1 + 1.96 * se)]
    out["pct_fewer"] = 100 * (1 - p1 / p0) if p0 else 0.0
    out["agent_hours_per_10k"] = 10 * (t["agent_min_per_1000"] - p["agent_min_per_1000"]) / 60
    out["customer_hours_per_10k"] = 10 * (t["customer_min_per_1000"] - p["customer_min_per_1000"]) / 60
    out["ship"] = out["ci95_per_1000"][0] > 0  # decision rule: ship only if the whole interval is a reduction
    return out


def sample_size(p0: float, drop: float = .2) -> int:
    """Viewers per arm to detect a `drop` relative fall from p0 (two-sided 5%, 80% power)."""
    p1, za, zb = p0 * (1 - drop), 1.96, 0.8416
    pbar = (p0 + p1) / 2
    return math.ceil((za * math.sqrt(2 * pbar * (1 - pbar)) + zb * math.sqrt(p0 * (1 - p0) + p1 * (1 - p1))) ** 2 / (p0 - p1) ** 2)


def examples(cust: pd.DataFrame) -> list[dict]:
    """One sample customer per situation the screen has to explain, as at their view date."""
    picks = [("now", cust.segment == "now"),
             ("window", (cust.segment == "window") & (cust.access_date <= cust.view_date)),
             ("window", (cust.segment == "window") & (cust.access_date > cust.view_date)),
             ("rises_57", (cust.segment == "rises_57") & (cust.pending_relief_gbp > 0)),
             ("protected", cust.segment == "protected")]
    out = []
    for seg, mask in picks:
        r = cust[mask].iloc[0]
        dob, view = r.date_of_birth.date(), r.view_date.date()
        s, start, closes = rule(dob, bool(r.protected_age), view)
        assert s == seg and start == r.access_date.date()
        y, m = time_left(start, view)
        out.append({"id": int(r.customer_id), "segment": seg, "born": dob.strftime("%B %Y"), "as_at": view.isoformat(),
                    "age": view.year - dob.year - ((view.month, view.day) < (dob.month, dob.day)),
                    "access_date": start.isoformat(), "years_left": y, "months_left": m,
                    "window_closes": closes.isoformat() if closes else None,
                    "at57": birthday(dob, 57).isoformat() if seg == "window" else None,
                    "selected_retirement_age": int(r.selected_retirement_age), "balance_gbp": int(r.balance_gbp),
                    "pending_relief_gbp": int(r.pending_relief_gbp)})
    return out


def build(data: Path = ROOT / "data") -> dict:
    cust, calls = frames(data)
    m = metrics(cust, calls)
    k = pension_calls(cust, calls)
    # Counts the prototype's team view recomputes from: viewers per segment and arm, calls per day after viewing.
    agg = {seg: {arm: {"viewers": int(((cust.segment == seg) & (cust.arm == arm)).sum()),
                       "days": [[int(len(d)), round(float(d.handle_minutes.sum()), 1), round(float(d.wait_minutes.sum()), 1)]
                                for d in (k[(k.segment == seg) & (k.arm == arm) & (k.day == day)] for day in range(14))]}
                 for arm in ("today", "plain_words")} for seg in SEGMENTS}
    reasons = (calls.groupby("reason").agg(calls=("call_id", "size"), handle=("handle_minutes", "mean"))
               .sort_values("calls", ascending=False).reset_index())
    phone = calls[calls.channel == "phone"]
    return {
        "summary": m,
        "by_segment": {s: metrics(cust, calls, segments=[s]) for s in SEGMENTS},
        "agg": agg,
        "reasons": [{"reason": r.reason, "calls": int(r.calls), "pct": round(100 * r.calls / len(calls), 1),
                     "handle": round(r.handle, 1)} for r in reasons.itertuples()],
        "median_wait": round(float(phone.wait_minutes.median()), 0),
        "sample_size_per_arm": sample_size(m["today"]["calls"] / m["today"]["viewers"]),
        "viewers": len(cust), "calls": len(calls), "test_days": int((cust.view_date.max() - cust.view_date.min()).days + 1),
        "examples": examples(cust),
    }


if __name__ == "__main__":
    out = build()
    (ROOT / "app" / "sipp.json").write_text(json.dumps(out, default=float, separators=(",", ":")))
    s = out["summary"]
    print(f"per 1,000 viewers: {s['today']['per_1000']:.1f} -> {s['plain_words']['per_1000']:.1f} "
          f"({s['pct_fewer']:.0f}% fewer, 95% CI {s['ci95_per_1000'][0]:.1f} to {s['ci95_per_1000'][1]:.1f} fewer)")
    print(f"agent hours saved per 10,000 viewers: {s['agent_hours_per_10k']:.1f}; customer hours: {s['customer_hours_per_10k']:.1f}")
    print(f"median phone wait {out['median_wait']:.0f} min; A/B sample size per arm for a 20% drop: {out['sample_size_per_arm']:,}")
    for seg, b in out["by_segment"].items():
        print(f"  {seg}: {b['today']['viewers'] + b['plain_words']['viewers']} viewers, {b['today']['per_1000']:.1f} -> {b['plain_words']['per_1000']:.1f}, ship={b['ship']}")
    for e in out["examples"]:
        print("  example", e)
