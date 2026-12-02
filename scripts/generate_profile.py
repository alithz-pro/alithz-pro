"""Generate a cohesive, single-screen Bento SVG for alithz-pro's GitHub Profile."""

from __future__ import annotations

import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

USERNAME = os.environ.get("GITHUB_REPOSITORY_OWNER", "alithz-pro")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT_PATH = Path(__file__).resolve().parent.parent / "assets" / "profile.svg"

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 8, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node {
              name
              color
            }
          }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""


def fetch_github_stats(username: str, token: str) -> dict[str, Any]:
    """Fetch live GitHub stats via GraphQL; fall back to defaults if offline/no token."""
    fallback = {
        "contributions": 139,
        "current_streak": 2,
        "longest_streak": 5,
        "stars": 0,
        "repos": 12,
        "languages": [
            {"name": "C#", "pct": 32.0, "color": "#a855f7"},
            {"name": "Python", "pct": 26.0, "color": "#38bdf8"},
            {"name": "C++", "pct": 18.0, "color": "#f472b6"},
            {"name": "TypeScript", "pct": 14.0, "color": "#60a5fa"},
            {"name": "JavaScript", "pct": 10.0, "color": "#facc15"},
        ],
    }
    if not token:
        return fallback

    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": username}}).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "alithz-pro-profile-generator",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            payload = json.loads(resp.read().decode())
        user = payload["data"]["user"]
    except Exception:
        return fallback

    repos_data = user["repositories"]
    stars = sum(r["stargazerCount"] for r in repos_data["nodes"])
    lang_bytes: dict[str, dict[str, Any]] = {}
    for repo in repos_data["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            color = edge["node"]["color"] or "#94a3b8"
            if name not in lang_bytes:
                lang_bytes[name] = {"size": 0, "color": color}
            lang_bytes[name]["size"] += edge["size"]

    total_bytes = sum(v["size"] for v in lang_bytes.values()) or 1
    top_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1]["size"], reverse=True)[:5]
    languages = [
        {"name": name, "pct": round(info["size"] * 100 / total_bytes, 1), "color": info["color"]}
        for name, info in top_langs
    ]
    if not languages:
        languages = fallback["languages"]

    cal = user["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    longest = 0
    running = 0
    for d in days:
        if d["contributionCount"] > 0:
            running += 1
            longest = max(longest, running)
        else:
            running = 0

    day_map = {d["date"]: d["contributionCount"] for d in days}
    today = datetime.now(timezone.utc).date()
    check_day = today if day_map.get(today.isoformat(), 0) > 0 else today - timedelta(days=1)
    current = 0
    while day_map.get(check_day.isoformat(), 0) > 0:
        current += 1
        check_day -= timedelta(days=1)

    return {
        "contributions": cal["totalContributions"],
        "current_streak": current,
        "longest_streak": longest,
        "stars": stars,
        "repos": repos_data["totalCount"],
        "languages": languages,
    }


def render_pills(items: list[tuple[str, str]], start_x: int, y: int) -> str:
    """Render compact, uniform tech-stack pills along a single row."""
    x = start_x
    parts: list[str] = []
    for label, accent in items:
        width = max(36, len(label) * 7 + 16)
        parts.append(
            f'<g transform="translate({x}, {y})">'
            f'<rect width="{width}" height="21" rx="6" fill="#131c2e" stroke="#233048" stroke-width="1"/>'
            f'<circle cx="9" cy="10.5" r="2.2" fill="{accent}"/>'
            f'<text x="16" y="14" class="mono" font-size="10" fill="#cbd5e1">{label}</text>'
            f"</g>"
        )
        x += width + 6
    return "\n      ".join(parts)


def render_languages(languages: list[dict[str, Any]]) -> tuple[str, str]:
    """Render segmented language bar and inline legend."""
    bar_width = 788.0
    x = 0.0
    bars: list[str] = []
    legends: list[str] = []
    leg_x = 0
    total_pct = sum(l["pct"] for l in languages) or 100.0

    for idx, lang in enumerate(languages):
        w = max(8.0, (lang["pct"] / total_pct) * bar_width)
        if idx == len(languages) - 1:
            w = max(8.0, bar_width - x)
        bars.append(
            f'<rect x="{x:.1f}" y="0" width="{w:.1f}" height="8" fill="{lang["color"]}"/>'
        )
        x += w

        legends.append(
            f'<g transform="translate({leg_x}, 0)">'
            f'<circle cx="4" cy="5" r="3.5" fill="{lang["color"]}"/>'
            f'<text x="13" y="8.5" class="sans" font-size="11.5" font-weight="500" fill="#cbd5e1">'
            f'{lang["name"]} <tspan class="mono" font-size="10.5" fill="#64748b">{lang["pct"]}%</tspan>'
            f"</text></g>"
        )
        leg_x += len(lang["name"]) * 7 + 68

    return "\n        ".join(bars), "\n        ".join(legends)


def build_svg(stats: dict[str, Any]) -> str:
    """Assemble the complete 850x430 Bento SVG."""
    row1 = render_pills(
        [("C++", "#f472b6"), ("C#", "#a855f7"), ("Python", "#38bdf8"), ("Java", "#fb923c"), ("JS / TS", "#facc15")],
        0,
        0,
    )
    row2 = render_pills(
        [(".NET", "#818cf8"), ("Django", "#34d399"), ("React", "#38bdf8"), ("PostgreSQL", "#60a5fa"), ("SQL Server", "#f87171")],
        0,
        28,
    )
    row3 = render_pills(
        [("Docker", "#38bdf8"), ("CI/CD", "#a78bfa"), ("Linux", "#fbbf24"), ("CDN", "#fb923c")],
        0,
        56,
    )
    lang_bars, lang_legends = render_languages(stats["languages"])

    return f"""<svg width="850" height="430" viewBox="0 0 850 430" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="accentLine" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#38bdf8"/>
      <stop offset="50%" stop-color="#818cf8"/>
      <stop offset="100%" stop-color="#c084fc"/>
    </linearGradient>
    <linearGradient id="laptopBeam" x1="0.5" y1="0" x2="0.5" y2="1">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.35"/>
      <stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>
    </linearGradient>
    <radialGradient id="heroGlow" cx="0.2" cy="0.2" r="0.8">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="artGlow" cx="0.5" cy="0.5" r="0.55">
      <stop offset="0%" stop-color="#818cf8" stop-opacity="0.18"/>
      <stop offset="100%" stop-color="#818cf8" stop-opacity="0"/>
    </radialGradient>
    <pattern id="subtleDots" width="18" height="18" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="0.9" fill="#334155" opacity="0.45"/>
    </pattern>
    <clipPath id="langBarClip">
      <rect x="0" y="0" width="788" height="8" rx="4"/>
    </clipPath>
  </defs>

  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
    @keyframes pulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.35; }} }}
    @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
    .pulse {{ animation: pulse 2.4s ease-in-out infinite; }}
    .cursor {{ animation: blink 1.1s step-end infinite; }}
  </style>

  <!-- Outer Canvas -->
  <rect width="850" height="430" rx="16" fill="#090d16"/>
  <rect width="850" height="430" rx="16" fill="url(#subtleDots)"/>

  <!-- CARD 1: HERO IDENTITY (Top-Left: 530x168) -->
  <g transform="translate(12, 12)">
    <rect width="530" height="168" rx="14" fill="#0e1422" stroke="#1e293b" stroke-width="1.2"/>
    <rect width="530" height="168" rx="14" fill="url(#heroGlow)"/>
    <path d="M 14 0.6 L 516 0.6" stroke="url(#accentLine)" stroke-width="2" stroke-linecap="round"/>

    <g transform="translate(26, 26)">
      <!-- Eyebrow Status Pill -->
      <rect width="196" height="22" rx="11" fill="#131c2e" stroke="#233048" stroke-width="1"/>
      <circle cx="13" cy="11" r="3.5" fill="#22c55e" class="pulse"/>
      <text x="24" y="14.5" class="mono" font-size="10" fill="#94a3b8">SBU // COMPUTER SCIENCE</text>

      <!-- Name -->
      <text x="0" y="62" class="sans" font-size="32" font-weight="800" fill="#f8fafc" letter-spacing="-0.6">
        Ali Taherzadeh
      </text>

      <!-- Role & University -->
      <text x="0" y="88" class="sans" font-size="14" font-weight="500" fill="#cbd5e1">
        Computer Science Student @ <tspan fill="#38bdf8" font-weight="600">Shahid Beheshti University</tspan>
      </text>

      <!-- Tagline -->
      <text x="0" y="114" class="mono" font-size="11.5" fill="#64748b">
        $ building systems, scalable backends &amp; cloud-native web apps<tspan fill="#38bdf8" class="cursor">_</tspan>
      </text>
    </g>
  </g>

  <!-- CARD 2: DEVELOPER AT LAPTOP ART (Top-Right: 284x168) -->
  <g transform="translate(554, 12)">
    <rect width="284" height="168" rx="14" fill="#0e1422" stroke="#1e293b" stroke-width="1.2"/>
    <rect width="284" height="168" rx="14" fill="url(#artGlow)"/>

    <!-- Floating Code Accents (Opacity animation only, zero layout shift!) -->
    <text x="32" y="42" class="mono pulse" font-size="14" font-weight="700" fill="#38bdf8">{{ }}</text>
    <text x="226" y="40" class="mono pulse" font-size="13" font-weight="700" fill="#818cf8">&lt;/&gt;</text>
    <circle cx="52" cy="72" r="2.2" fill="#c084fc" class="pulse"/>
    <circle cx="238" cy="78" r="2" fill="#38bdf8" class="pulse"/>

    <!-- Desk & Developer Scene -->
    <g transform="translate(52, 20)">
      <polygon points="48,108 132,108 152,38 28,38" fill="url(#laptopBeam)"/>

      <!-- Developer Silhouette -->
      <g transform="translate(62, 16)">
        <path d="M4,92 C4,66 17,55 30,55 C43,55 56,66 56,92 Z" fill="#162033" stroke="#2a3a57" stroke-width="1.2"/>
        <circle cx="30" cy="31" r="16" fill="#0b1120" stroke="#475569" stroke-width="1.4"/>
        <path d="M15,28 C15,17 23,13 31,14 C40,15 45,21 45,28 C38,23 22,23 15,28 Z" fill="#334155"/>
        <path d="M13,31 C13,18 21,12 30,12 C39,12 47,18 47,31" stroke="#38bdf8" stroke-width="2.2" fill="none"/>
        <rect x="10" y="27" width="5.5" height="11" rx="2.5" fill="#38bdf8"/>
        <rect x="44.5" y="27" width="5.5" height="11" rx="2.5" fill="#38bdf8"/>
      </g>

      <!-- Glowing Laptop -->
      <g transform="translate(46, 84)">
        <rect x="6" y="0" width="80" height="44" rx="5" fill="#0b1120" stroke="#38bdf8" stroke-width="1.4"/>
        <rect x="16" y="10" width="32" height="3.5" rx="1.75" fill="#38bdf8" opacity="0.9"/>
        <rect x="16" y="18" width="48" height="3.5" rx="1.75" fill="#818cf8" opacity="0.85"/>
        <rect x="16" y="26" width="38" height="3.5" rx="1.75" fill="#c084fc" opacity="0.8"/>
        <circle cx="46" cy="36" r="2.2" fill="#38bdf8" class="pulse"/>
        <path d="M0,44 L92,44 L98,49 L-6,49 Z" fill="#334155"/>
      </g>

      <!-- Coffee Mug -->
      <g transform="translate(148, 112)">
        <rect x="0" y="0" width="14" height="16" rx="2.5" fill="#162033" stroke="#475569" stroke-width="1.2"/>
        <path d="M14,4 C18,4 18,12 14,12" stroke="#475569" stroke-width="1.3" fill="none"/>
      </g>

      <line x1="12" y1="133" x2="174" y2="133" stroke="#233048" stroke-width="1.5" stroke-linecap="round"/>
    </g>
  </g>

  <!-- CARD 3: TECH STACK (Middle-Left: 430x132) -->
  <g transform="translate(12, 192)">
    <rect width="430" height="132" rx="14" fill="#0e1422" stroke="#1e293b" stroke-width="1.2"/>
    <text x="20" y="25" class="mono" font-size="10.5" font-weight="700" fill="#64748b" letter-spacing="1.2">TECH STACK</text>
    <g transform="translate(20, 38)">
      {row1}
      {row2}
      {row3}
    </g>
  </g>

  <!-- CARD 4: GITHUB METRICS (Middle-Right: 384x132) -->
  <g transform="translate(454, 192)">
    <rect width="384" height="132" rx="14" fill="#0e1422" stroke="#1e293b" stroke-width="1.2"/>
    <text x="20" y="25" class="mono" font-size="10.5" font-weight="700" fill="#64748b" letter-spacing="1.2">GITHUB METRICS</text>

    <g transform="translate(20, 48)">
      <!-- KPI 1 -->
      <text x="0" y="26" class="sans" font-size="26" font-weight="800" fill="#f8fafc">{stats["contributions"]}</text>
      <text x="0" y="45" class="sans" font-size="11" fill="#38bdf8">Contributions</text>
      <line x1="88" y1="4" x2="88" y2="52" stroke="#1e293b" stroke-width="1"/>

      <!-- KPI 2 -->
      <text x="104" y="26" class="sans" font-size="26" font-weight="800" fill="#f8fafc">{stats["current_streak"]}d</text>
      <text x="104" y="45" class="sans" font-size="11" fill="#818cf8">Current Streak</text>
      <line x1="194" y1="4" x2="194" y2="52" stroke="#1e293b" stroke-width="1"/>

      <!-- KPI 3 -->
      <text x="210" y="26" class="sans" font-size="26" font-weight="800" fill="#f8fafc">{stats["longest_streak"]}d</text>
      <text x="210" y="45" class="sans" font-size="11" fill="#c084fc">Best Streak</text>
      <line x1="286" y1="4" x2="286" y2="52" stroke="#1e293b" stroke-width="1"/>

      <!-- KPI 4 -->
      <text x="302" y="26" class="sans" font-size="26" font-weight="800" fill="#f8fafc">{stats["repos"]}</text>
      <text x="302" y="45" class="sans" font-size="11" fill="#34d399">Public Repos</text>
    </g>
  </g>

  <!-- CARD 5: TOP LANGUAGES (Bottom-Full: 826x82) -->
  <g transform="translate(12, 336)">
    <rect width="826" height="82" rx="14" fill="#0e1422" stroke="#1e293b" stroke-width="1.2"/>
    <text x="20" y="24" class="mono" font-size="10.5" font-weight="700" fill="#64748b" letter-spacing="1.2">TOP LANGUAGES</text>
    <text x="806" y="24" text-anchor="end" class="mono" font-size="10.5" fill="#475569">@alithz-pro</text>

    <g transform="translate(20, 36)" clip-path="url(#langBarClip)">
      {lang_bars}
    </g>

    <g transform="translate(20, 56)">
      {lang_legends}
    </g>
  </g>
</svg>
"""


def main() -> None:
    stats = fetch_github_stats(USERNAME, TOKEN)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(build_svg(stats), encoding="utf-8")
    print(f"Generated {OUT_PATH} for {USERNAME}: {stats}")


if __name__ == "__main__":
    main()
