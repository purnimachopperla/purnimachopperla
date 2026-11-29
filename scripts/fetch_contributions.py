#!/usr/bin/env python3
"""
Scrape real daily contribution counts from GitHub's public, unauthenticated
contributions endpoint and optionally enrich with live portfolio stats
(LeetCode, CodeChef, GeeksforGeeks, HackerRank, GitHub repos/stars) from
https://purnima-portfolio.onrender.com/api/stats.

Writes data/contributions.json consumed by scripts/render_readme_cards.py.
Run daily by .github/workflows/update-profile-art.yml.
"""
import datetime
import json
import os
import re
import sys

import requests
from bs4 import BeautifulSoup

USERNAME = os.environ.get("GH_PROFILE_USER", "purnimachopperla")
PORTFOLIO_STATS_URL = os.environ.get(
    "PORTFOLIO_STATS_URL", "https://purnima-portfolio.onrender.com/api/stats"
)
CONTRIB_URL = f"https://github.com/users/{USERNAME}/contributions"
OUT_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "contributions.json")

FEATURED_REPOS = [
    "AI-Healthcare-App",
    "Student-Academic-Management-System",
    "Focus-Management-System",
]

DEFAULT_PORTFOLIO_STATS = {
    "public_repos": 11,
    "total_solved": 1241,
    "leetcode_solved": 145,
    "codechef_stars": "2★",
    "gfg_solved": 221,
    "hackerrank_badges": 5,
    "repo_stars": {
        "AI-Healthcare-App": 4,
        "Student-Academic-Management-System": 4,
        "Focus-Management-System": 4,
    },
}


def load_previous_portfolio_stats():
    if not os.path.exists(OUT_PATH):
        return dict(DEFAULT_PORTFOLIO_STATS)
    try:
        with open(OUT_PATH, "r", encoding="utf-8") as f:
            prev = json.load(f)
        stats = prev.get("portfolio_stats")
        if isinstance(stats, dict):
            merged = dict(DEFAULT_PORTFOLIO_STATS)
            merged.update(stats)
            return merged
    except Exception:
        pass
    return dict(DEFAULT_PORTFOLIO_STATS)


def fetch_days():
    resp = requests.get(
        CONTRIB_URL,
        headers={"User-Agent": "profile-readme-bot/1.0"},
        timeout=30,
    )
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    cells = soup.select("td.ContributionCalendar-day")
    if not cells:
        print(
            "no calendar cells found -- github markup may have changed",
            file=sys.stderr,
        )
        sys.exit(1)

    days = []
    for td in cells:
        date = td.get("data-date")
        if not date:
            continue
        td_id = td.get("id")
        tooltip_el = soup.find("tool-tip", attrs={"for": td_id}) if td_id else None
        text = tooltip_el.get_text(strip=True) if tooltip_el else ""
        if re.search(r"no contributions", text, re.I):
            count = 0
        else:
            m = re.match(r"(\d+)", text)
            count = int(m.group(1)) if m else 0
        days.append(
            {
                "date": date,
                "count": count,
                "level": int(td.get("data-level") or 0),
            }
        )

    days.sort(key=lambda d: d["date"])
    return days


def compute_current_streak(days):
    idx = len(days) - 1
    if days[idx]["count"] == 0:
        idx -= 1  # today isn't over yet -- don't break the streak on it
    streak = 0
    end_idx = idx
    while idx >= 0 and days[idx]["count"] > 0:
        streak += 1
        idx -= 1
    start_idx = idx + 1
    if streak == 0:
        return 0, None, None
    return streak, days[start_idx]["date"], days[end_idx]["date"]


def compute_longest_streak(days):
    longest = run = 0
    longest_start = longest_end = None
    run_start_idx = None
    for i, d in enumerate(days):
        if d["count"] > 0:
            if run == 0:
                run_start_idx = i
            run += 1
            if run > longest:
                longest = run
                longest_start = days[run_start_idx]["date"]
                longest_end = days[i]["date"]
        else:
            run = 0
    return longest, longest_start, longest_end


def fetch_portfolio_stats():
    stats = load_previous_portfolio_stats()
    headers = {"User-Agent": "profile-readme-bot/1.0"}

    # 1. Live competitive programming stats from portfolio API (best-effort)
    try:
        r = requests.get(PORTFOLIO_STATS_URL, headers=headers, timeout=25)
        if r.ok:
            payload = r.json()
            if isinstance(payload.get("totalSolved"), int) and payload["totalSolved"] > 0:
                stats["total_solved"] = payload["totalSolved"]
            for p in payload.get("platforms", []):
                if not p.get("ok"):
                    continue
                plat = p.get("platform")
                metrics = {
                    m["label"].lower(): m["value"]
                    for m in p.get("metrics", [])
                    if "label" in m and "value" in m
                }
                if plat == "github" and isinstance(metrics.get("public repos"), int):
                    stats["public_repos"] = metrics["public repos"]
                elif plat == "leetcode" and isinstance(metrics.get("problems solved"), int):
                    stats["leetcode_solved"] = metrics["problems solved"]
                elif plat == "codechef" and metrics.get("stars"):
                    stats["codechef_stars"] = str(metrics["stars"])
                elif plat == "geeksforgeeks" and isinstance(metrics.get("problems solved"), int):
                    stats["gfg_solved"] = metrics["problems solved"]
                elif plat == "hackerrank" and isinstance(metrics.get("badges earned"), int):
                    stats["hackerrank_badges"] = metrics["badges earned"]
    except Exception as e:
        print(f"portfolio stats API skipped: {e}")

    # 2. GitHub public repos & stars fallback/refresh
    try:
        u = requests.get(
            f"https://api.github.com/users/{USERNAME}", headers=headers, timeout=12
        )
        if u.ok:
            pr = u.json().get("public_repos")
            if isinstance(pr, int) and pr > 0:
                stats["public_repos"] = pr
        repo_stars = dict(stats.get("repo_stars", {}))
        for name in FEATURED_REPOS:
            rr = requests.get(
                f"https://api.github.com/repos/{USERNAME}/{name}",
                headers=headers,
                timeout=10,
            )
            if rr.ok:
                repo_stars[name] = rr.json().get("stargazers_count", 0)
        stats["repo_stars"] = repo_stars
    except Exception as e:
        print(f"github repo API skipped: {e}")

    return stats


def build_data(days, portfolio_stats):
    total = sum(d["count"] for d in days)
    active_days = sum(1 for d in days if d["count"] > 0)
    best = max(days, key=lambda d: d["count"])
    cur_len, cur_start, cur_end = compute_current_streak(days)
    long_len, long_start, long_end = compute_longest_streak(days)

    monthly = {}
    for d in days:
        key = d["date"][:7]
        monthly[key] = monthly.get(key, 0) + d["count"]
    monthly_list = [{"month": k, "total": v} for k, v in sorted(monthly.items())]

    return {
        "username": USERNAME,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        ),
        "range": {"start": days[0]["date"], "end": days[-1]["date"]},
        "total_contributions": total,
        "active_days": active_days,
        "avg_per_active_day": round(total / active_days, 1) if active_days else 0,
        "current_streak": {"length": cur_len, "start": cur_start, "end": cur_end},
        "longest_streak": {"length": long_len, "start": long_start, "end": long_end},
        "best_day": {"date": best["date"], "count": best["count"]},
        "monthly": monthly_list,
        "days": days,
        "portfolio_stats": portfolio_stats,
    }


if __name__ == "__main__":
    days = fetch_days()
    portfolio_stats = fetch_portfolio_stats()
    data = build_data(days, portfolio_stats)
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print(
        f"wrote {OUT_PATH}: {data['total_contributions']} contributions, "
        f"current streak {data['current_streak']['length']}, "
        f"longest streak {data['longest_streak']['length']}, "
        f"total DSA solved {portfolio_stats['total_solved']}"
    )
