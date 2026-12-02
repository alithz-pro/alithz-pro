"""Generate a minimalist, single-screen Bento SVG with particle motion and AI/ML stack."""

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

# Crisp 12x12 minimal vector icon paths (placed inside each tech pill)
ICONS: dict[str, str] = {
    "code": '<path d="M4 3L1 6l3 3M8 3l3 3-3 3" stroke="{c}" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" fill="none"/>',
    "hash": '<path d="M4 2v8M8 2v8M2 4.5h8M2 7.5h8" stroke="{c}" stroke-width="1.3" stroke-linecap="round"/>',
    "py": '<circle cx="4.5" cy="4.5" r="2" fill="none" stroke="{c}" stroke-width="1.3"/><circle cx="7.5" cy="7.5" r="2" fill="none" stroke="{c}" stroke-width="1.3"/>',
    "cup": '<path d="M2.5 4h5.5v3.5a2.5 2.5 0 0 1-5 0V4zm5.5.5h1.2a1.2 1.2 0 0 1 0 2.4H8" stroke="{c}" stroke-width="1.2" fill="none"/>',
    "braces": '<path d="M4.5 2.5C3.3 2.5 3.3 4 3.3 4.8c0 .6-.6 1.2-1.3 1.2.7 0 1.3.6 1.3 1.2 0 .8 0 2.3 1.2 2.3M7.5 2.5c1.2 0 1.2 1.5 1.2 2.3 0 .6.6 1.2 1.3 1.2-.7 0-1.3.6-1.3 1.2 0 .8 0 2.3-1.2 2.3" stroke="{c}" stroke-width="1.2" stroke-linecap="round" fill="none"/>',
    "atom": '<circle cx="6" cy="6" r="1.4" fill="{c}"/><ellipse cx="6" cy="6" rx="4.5" ry="1.8" stroke="{c}" stroke-width="1.1" fill="none"/><ellipse cx="6" cy="6" rx="4.5" ry="1.8" transform="rotate(60 6 6)" stroke="{c}" stroke-width="1.1" fill="none"/>',
    "db": '<ellipse cx="6" cy="3.2" rx="3.8" ry="1.4" stroke="{c}" stroke-width="1.2" fill="none"/><path d="M2.2 3.2v5.6c0 .8 1.7 1.4 3.8 1.4s3.8-.6 3.8-1.4V3.2" stroke="{c}" stroke-width="1.2" fill="none"/>',
    "box": '<path d="M6 1.8L10 4v4l-4 2.2L2 8V4l4-2.2z" stroke="{c}" stroke-width="1.2" fill="none"/><path d="M2 4l4 2.2L10 4M6 6.2v4" stroke="{c}" stroke-width="1.1" fill="none"/>',
    "gear": '<circle cx="6" cy="6" r="2" stroke="{c}" stroke-width="1.3" fill="none"/><path d="M6 1.5v1.3M6 9.2v1.3M1.5 6h1.3M9.2 6h1.3" stroke="{c}" stroke-width="1.3" stroke-linecap="round"/>',
    "term": '<rect x="1.8" y="2.5" width="8.4" height="7" rx="1.4" stroke="{c}" stroke-width="1.2" fill="none"/><path d="M3.8 5l1.5 1.2-1.5 1.2M6.2 7.4h2" stroke="{c}" stroke-width="1.1" stroke-linecap="round"/>',
    "cloud": '<path d="M3.5 9h5.2a2 2 0 0 0 .3-3.9 2.7 2.7 0 0 0-5.2-.6A1.8 1.8 0 0 0 3.5 9z" stroke="{c}" stroke-width="1.2" fill="none"/>',
    "brain": '<circle cx="3.5" cy="4" r="1.2" fill="{c}"/><circle cx="8.5" cy="4" r="1.2" fill="{c}"/><circle cx="6" cy="8.5" r="1.2" fill="{c}"/><path d="M3.5 4l5 0M3.5 4L6 8.5M8.5 4L6 8.5" stroke="{c}" stroke-width="1.1"/>',
    "eye": '<path d="M1.5 6s1.8-3 4.5-3 4.5 3 4.5 3-1.8 3-4.5 3-4.5-3-4.5-3z" stroke="{c}" stroke-width="1.2" fill="none"/><circle cx="6" cy="6" r="1.3" fill="{c}"/>',
    "spark": '<path d="M6 1.5l1 3 3 1-3 1-1 3-1-3-3-1 3-1 1-3z" stroke="{c}" stroke-width="1.1" fill="none"/>',
    "wave": '<path d="M1.5 6h1.8l1.2-3 1.5 6 1.4-4 1 1h2.1" stroke="{c}" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round" fill="none"/>',
    "chart": '<path d="M2.5 9.5V6.5M6 9.5V3.5M9.5 9.5V5" stroke="{c}" stroke-width="1.5" stroke-linecap="round"/>',
}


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


def render_pills(items: list[tuple[str, str, str]], y: int) -> str:
    """Render minimal tech pills with crisp 12x12 vector icons."""
    x = 0
    parts: list[str] = []
    for label, icon_key, accent in items:
        width = max(46, round(len(label) * 6.2 + 28))
        icon_svg = ICONS[icon_key].format(c=accent)
        parts.append(
            f'<g transform="translate({x}, {y})">'
            f'<rect width="{width}" height="21" rx="6" fill="#111827" stroke="#1f2937" stroke-width="1"/>'
            f'<g transform="translate(6, 4.5)">{icon_svg}</g>'
            f'<text x="22" y="14" class="mono" font-size="9.5" fill="#cbd5e1">{label}</text>'
            f"</g>"
        )
        x += width + 6
    return "\n      ".join(parts)


def render_languages(languages: list[dict[str, Any]]) -> tuple[str, str]:
    """Render minimal segmented language bar and inline legend."""
    bar_width = 786.0
    x = 0.0
    bars: list[str] = []
    legends: list[str] = []
    leg_x = 0
    total_pct = sum(l["pct"] for l in languages) or 100.0

    for idx, lang in enumerate(languages):
        w = max(8.0, (lang["pct"] / total_pct) * bar_width)
        if idx == len(languages) - 1:
            w = max(8.0, bar_width - x)
        bars.append(f'<rect x="{x:.1f}" y="0" width="{w:.1f}" height="6" fill="{lang["color"]}"/>')
        x += w

        legends.append(
            f'<g transform="translate({leg_x}, 0)">'
            f'<circle cx="3.5" cy="4.5" r="3" fill="{lang["color"]}"/>'
            f'<text x="11" y="8" class="sans" font-size="11" font-weight="500" fill="#cbd5e1">'
            f'{lang["name"]} <tspan class="mono" font-size="10" fill="#64748b">{lang["pct"]}%</tspan>'
            f"</text></g>"
        )
        leg_x += len(lang["name"]) * 6.8 + 64

    return "\n        ".join(bars), "\n        ".join(legends)


def build_svg(stats: dict[str, Any]) -> str:
    """Assemble the minimalist 850x455 Bento SVG with animated gradient & particles."""
    row1 = render_pills(
        [
            ("C++", "code", "#f472b6"),
            ("C#", "hash", "#a855f7"),
            ("Python", "py", "#38bdf8"),
            ("Java", "cup", "#fb923c"),
            ("JS / TS", "braces", "#facc15"),
            (".NET", "code", "#818cf8"),
        ],
        0,
    )
    row2 = render_pills(
        [
            ("Django", "code", "#34d399"),
            ("React", "atom", "#38bdf8"),
            ("PostgreSQL", "db", "#60a5fa"),
            ("SQL Server", "db", "#f87171"),
            ("Docker", "box", "#38bdf8"),
        ],
        0,
    )
    row3 = render_pills(
        [
            ("CI/CD", "gear", "#a78bfa"),
            ("Linux", "term", "#fbbf24"),
            ("CDN", "cloud", "#fb923c"),
            ("AI / ML", "brain", "#38bdf8"),
            ("Computer Vision", "eye", "#c084fc"),
        ],
        0,
    )
    row4 = render_pills(
        [
            ("NLP &amp; LLMs", "spark", "#818cf8"),
            ("Data Science", "chart", "#34d399"),
            ("Signal Processing", "wave", "#f472b6"),
        ],
        0,
    )
    lang_bars, lang_legends = render_languages(stats["languages"])

    return f"""<svg width="850" height="455" viewBox="0 0 850 455" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="accentLine" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#38bdf8"/>
      <stop offset="50%" stop-color="#818cf8"/>
      <stop offset="100%" stop-color="#c084fc"/>
    </linearGradient>
    <linearGradient id="ambientSweep" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.10">
        <animate attributeName="stop-opacity" values="0.06;0.14;0.06" dur="7s" repeatCount="indefinite"/>
      </stop>
      <stop offset="50%" stop-color="#818cf8" stop-opacity="0.05"/>
      <stop offset="100%" stop-color="#c084fc" stop-opacity="0.11">
        <animate attributeName="stop-opacity" values="0.12;0.05;0.12" dur="7s" repeatCount="indefinite"/>
      </stop>
    </linearGradient>
    <linearGradient id="laptopBeam" x1="0.5" y1="0" x2="0.5" y2="1">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.32"/>
      <stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>
    </linearGradient>
    <radialGradient id="orbCyan" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.18"/>
      <stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="orbViolet" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0%" stop-color="#818cf8" stop-opacity="0.18"/>
      <stop offset="100%" stop-color="#818cf8" stop-opacity="0"/>
    </radialGradient>
    <pattern id="subtleDots" width="22" height="22" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="0.8" fill="#334155" opacity="0.4"/>
    </pattern>
    <clipPath id="langBarClip">
      <rect x="0" y="0" width="786" height="6" rx="3"/>
    </clipPath>
    <clipPath id="canvasClip">
      <rect width="850" height="455" rx="16"/>
    </clipPath>
  </defs>

  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
    @keyframes pulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.3; }} }}
    @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
    .pulse {{ animation: pulse 2.6s ease-in-out infinite; }}
    .cursor {{ animation: blink 1.1s step-end infinite; }}
  </style>

  <g clip-path="url(#canvasClip)">
    <!-- Deep Dark Canvas + Animated Gradient Sweep -->
    <rect width="850" height="455" fill="#070b13"/>
    <rect width="850" height="455" fill="url(#ambientSweep)"/>
    <rect width="850" height="455" fill="url(#subtleDots)"/>

    <!-- Drifting Ambient Gradient Orbs -->
    <circle cx="160" cy="80" r="210" fill="url(#orbCyan)">
      <animate attributeName="cx" values="140;210;140" dur="14s" repeatCount="indefinite"/>
      <animate attributeName="cy" values="70;110;70" dur="11s" repeatCount="indefinite"/>
    </circle>
    <circle cx="710" cy="360" r="220" fill="url(#orbViolet)">
      <animate attributeName="cx" values="710;640;710" dur="16s" repeatCount="indefinite"/>
      <animate attributeName="cy" values="360;310;360" dur="12s" repeatCount="indefinite"/>
    </circle>

    <!-- Floating Ambient Particles Constellation -->
    <g opacity="0.65">
      <line x1="80" y1="30" x2="190" y2="55" stroke="#38bdf8" stroke-width="0.6" stroke-opacity="0.2"/>
      <line x1="480" y1="22" x2="560" y2="60" stroke="#818cf8" stroke-width="0.6" stroke-opacity="0.2"/>
      <line x1="760" y1="190" x2="820" y2="260" stroke="#c084fc" stroke-width="0.6" stroke-opacity="0.2"/>
      <circle cx="80" cy="30" r="1.6" fill="#38bdf8">
        <animate attributeName="cy" values="30;22;30" dur="5s" repeatCount="indefinite"/>
        <animate attributeName="opacity" values="0.2;0.85;0.2" dur="5s" repeatCount="indefinite"/>
      </circle>
      <circle cx="190" cy="55" r="1.3" fill="#818cf8">
        <animate attributeName="cy" values="55;63;55" dur="6s" repeatCount="indefinite"/>
        <animate attributeName="opacity" values="0.7;0.2;0.7" dur="6s" repeatCount="indefinite"/>
      </circle>
      <circle cx="480" cy="22" r="1.5" fill="#c084fc">
        <animate attributeName="cx" values="480;492;480" dur="7s" repeatCount="indefinite"/>
        <animate attributeName="opacity" values="0.3;0.9;0.3" dur="4s" repeatCount="indefinite"/>
      </circle>
      <circle cx="820" cy="260" r="1.6" fill="#38bdf8">
        <animate attributeName="cy" values="260;248;260" dur="5.5s" repeatCount="indefinite"/>
        <animate attributeName="opacity" values="0.25;0.85;0.25" dur="5.5s" repeatCount="indefinite"/>
      </circle>
      <circle cx="44" cy="410" r="1.4" fill="#818cf8">
        <animate attributeName="cy" values="410;398;410" dur="6.2s" repeatCount="indefinite"/>
        <animate attributeName="opacity" values="0.2;0.75;0.2" dur="6.2s" repeatCount="indefinite"/>
      </circle>
    </g>

    <!-- CARD 1: HERO IDENTITY (Top-Left: 530x154) -->
    <g transform="translate(12, 12)">
      <rect width="530" height="154" rx="14" fill="#0d1320" fill-opacity="0.88" stroke="#1e293b" stroke-width="1"/>
      <path d="M 14 0.6 L 516 0.6" stroke="url(#accentLine)" stroke-width="1.8" stroke-linecap="round"/>

      <g transform="translate(24, 22)">
        <rect width="194" height="21" rx="10.5" fill="#111827" stroke="#1f2937" stroke-width="1"/>
        <circle cx="12" cy="10.5" r="3" fill="#22c55e" class="pulse"/>
        <text x="22" y="14" class="mono" font-size="9.5" fill="#94a3b8">SBU // COMPUTER SCIENCE</text>

        <text x="0" y="56" class="sans" font-size="30" font-weight="800" fill="#f8fafc" letter-spacing="-0.6">
          Ali Taherzadeh
        </text>

        <text x="0" y="80" class="sans" font-size="13.5" font-weight="500" fill="#cbd5e1">
          Computer Science Student @ <tspan fill="#38bdf8" font-weight="600">Shahid Beheshti University</tspan>
        </text>

        <text x="0" y="105" class="mono" font-size="11" fill="#64748b">
          $ software engineering · ai &amp; ml · computer vision · nlp<tspan fill="#38bdf8" class="cursor">_</tspan>
        </text>
      </g>
    </g>

    <!-- CARD 2: DEVELOPER AT LAPTOP ART (Top-Right: 284x154) -->
    <g transform="translate(554, 12)">
      <rect width="284" height="154" rx="14" fill="#0d1320" fill-opacity="0.88" stroke="#1e293b" stroke-width="1"/>

      <text x="28" y="38" class="mono pulse" font-size="13" font-weight="700" fill="#38bdf8">{{ }}</text>
      <text x="230" y="36" class="mono pulse" font-size="12" font-weight="700" fill="#818cf8">&lt;/&gt;</text>

      <g transform="translate(52, 14)">
        <polygon points="48,104 132,104 150,36 30,36" fill="url(#laptopBeam)"/>

        <g transform="translate(62, 14)">
          <path d="M4,90 C4,64 17,53 30,53 C43,53 56,64 56,90 Z" fill="#151f32" stroke="#25344f" stroke-width="1.1"/>
          <circle cx="30" cy="30" r="15" fill="#0b1120" stroke="#475569" stroke-width="1.3"/>
          <path d="M16,27 C16,17 23,13 31,14 C39,15 44,20 44,27 C38,22 22,22 16,27 Z" fill="#334155"/>
          <path d="M14,30 C14,18 21,12 30,12 C39,12 46,18 46,30" stroke="#38bdf8" stroke-width="2" fill="none"/>
          <rect x="11" y="26" width="5" height="10" rx="2.5" fill="#38bdf8"/>
          <rect x="44" y="26" width="5" height="10" rx="2.5" fill="#38bdf8"/>
        </g>

        <g transform="translate(46, 80)">
          <rect x="6" y="0" width="80" height="42" rx="5" fill="#0b1120" stroke="#38bdf8" stroke-width="1.3"/>
          <rect x="16" y="9" width="30" height="3" rx="1.5" fill="#38bdf8" opacity="0.9"/>
          <rect x="16" y="17" width="46" height="3" rx="1.5" fill="#818cf8" opacity="0.85"/>
          <rect x="16" y="25" width="36" height="3" rx="1.5" fill="#c084fc" opacity="0.8"/>
          <circle cx="46" cy="34" r="2" fill="#38bdf8" class="pulse"/>
          <path d="M0,42 L92,42 L98,47 L-6,47 Z" fill="#334155"/>
        </g>

        <g transform="translate(148, 106)">
          <rect x="0" y="0" width="13" height="15" rx="2.5" fill="#151f32" stroke="#475569" stroke-width="1.1"/>
          <path d="M13,4 C17,4 17,11 13,11" stroke="#475569" stroke-width="1.2" fill="none"/>
        </g>

        <line x1="12" y1="127" x2="174" y2="127" stroke="#1e293b" stroke-width="1.4" stroke-linecap="round"/>
      </g>
    </g>

    <!-- CARD 3: TECH & AI STACK WITH MINIMAL LOGOS (Middle-Left: 500x174) -->
    <g transform="translate(12, 178)">
      <rect width="500" height="174" rx="14" fill="#0d1320" fill-opacity="0.88" stroke="#1e293b" stroke-width="1"/>
      <text x="20" y="24" class="mono" font-size="10" font-weight="700" fill="#64748b" letter-spacing="1.2">STACK &amp; AI DOMAINS</text>
      <g transform="translate(20, 36)">
        {row1}
        {row2}
        {row3}
        {row4}
      </g>
    </g>

    <!-- CARD 4: MINIMAL GITHUB METRICS (Middle-Right: 314x174) -->
    <g transform="translate(524, 178)">
      <rect width="314" height="174" rx="14" fill="#0d1320" fill-opacity="0.88" stroke="#1e293b" stroke-width="1"/>
      <text x="20" y="24" class="mono" font-size="10" font-weight="700" fill="#64748b" letter-spacing="1.2">GITHUB METRICS</text>

      <g transform="translate(22, 46)">
        <!-- Top Row -->
        <text x="0" y="22" class="sans" font-size="22" font-weight="700" fill="#f8fafc">{stats["contributions"]}</text>
        <text x="0" y="38" class="mono" font-size="10" fill="#38bdf8">Contributions</text>

        <line x1="132" y1="4" x2="132" y2="42" stroke="#1e293b" stroke-width="1"/>

        <text x="150" y="22" class="sans" font-size="22" font-weight="700" fill="#f8fafc">{stats["current_streak"]}d</text>
        <text x="150" y="38" class="mono" font-size="10" fill="#818cf8">Current Streak</text>

        <!-- Horizontal Divider -->
        <line x1="0" y1="54" x2="270" y2="54" stroke="#1e293b" stroke-width="1"/>

        <!-- Bottom Row -->
        <text x="0" y="84" class="sans" font-size="22" font-weight="700" fill="#f8fafc">{stats["longest_streak"]}d</text>
        <text x="0" y="100" class="mono" font-size="10" fill="#c084fc">Best Streak</text>

        <line x1="132" y1="66" x2="132" y2="104" stroke="#1e293b" stroke-width="1"/>

        <text x="150" y="84" class="sans" font-size="22" font-weight="700" fill="#f8fafc">{stats["repos"]}</text>
        <text x="150" y="100" class="mono" font-size="10" fill="#34d399">Public Repos</text>
      </g>
    </g>

    <!-- CARD 5: MINIMAL TOP LANGUAGES (Bottom-Full: 826x79) -->
    <g transform="translate(12, 364)">
      <rect width="826" height="79" rx="14" fill="#0d1320" fill-opacity="0.88" stroke="#1e293b" stroke-width="1"/>
      <text x="20" y="23" class="mono" font-size="10" font-weight="700" fill="#64748b" letter-spacing="1.2">TOP LANGUAGES</text>
      <text x="806" y="23" text-anchor="end" class="mono" font-size="10" fill="#475569">@alithz-pro</text>

      <g transform="translate(20, 35)" clip-path="url(#langBarClip)">
        {lang_bars}
      </g>

      <g transform="translate(20, 54)">
        {lang_legends}
      </g>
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
