"""Generate a unified, single-screen Bento SVG + matching contact cards with official logos."""

from __future__ import annotations

import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

USERNAME = os.environ.get("GITHUB_REPOSITORY_OWNER", "alithz-pro")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT_DIR / "assets"
ICONS_CACHE = Path(__file__).resolve().parent / "icons_cache.json"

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

# Official 24x24 LinkedIn & clean C# / Signal fallbacks
LINKEDIN_PATH = (
    "M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 "
    "2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 "
    "4.267 5.455v6.286zM5.337 7.433a2.062 2.062 0 0 1-2.063-2.065 2.064 2.064 0 1 1 2.063 "
    "2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542"
    "C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 "
    "22.222 0h.003z"
)
CSHARP_PATH = (
    "M12 1.5l9.1 5.25v10.5L12 22.5l-9.1-5.25V6.75L12 1.5zm0 5.1a5.4 5.4 0 1 0 0 10.8 5.4 "
    "5.4 0 0 0 3.9-1.66l-1.95-1.95A2.7 2.7 0 1 1 12 9.3a2.68 2.68 0 0 1 1.95.84l1.95-1.95"
    "A5.38 5.38 0 0 0 12 6.6zm4.2 3.3v1.35h-1.35v1.35h1.35V14h1.2v-1.4h1.35v-1.35H17.4V9.9h-1.2z"
)
SIGNAL_PATH = (
    "M2 12h3.2l2.3-6.5 3.2 13 3.1-9.5 2.1 4.5 1.8-1.5H22"
)


def load_icons() -> dict[str, dict[str, str]]:
    """Load cached official Simple Icons SVG paths."""
    if ICONS_CACHE.exists():
        return json.loads(ICONS_CACHE.read_text(encoding="utf-8"))
    return {}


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


def render_languages(languages: list[dict[str, Any]]) -> tuple[str, str]:
    """Render segmented language bar (364px wide) and clean 2-row legend."""
    bar_width = 364.0
    x = 0.0
    bars: list[str] = []
    legends: list[str] = []
    total_pct = sum(l["pct"] for l in languages) or 100.0

    for idx, lang in enumerate(languages):
        w = max(8.0, (lang["pct"] / total_pct) * bar_width)
        if idx == len(languages) - 1:
            w = max(8.0, bar_width - x)
        bars.append(f'<rect x="{x:.1f}" y="0" width="{w:.1f}" height="8" fill="{lang["color"]}"/>')
        x += w

        col = idx % 3
        row = idx // 3
        lx = col * 124
        ly = row * 19
        legends.append(
            f'<g transform="translate({lx}, {ly})">'
            f'<circle cx="4" cy="4.5" r="3.5" fill="{lang["color"]}"/>'
            f'<text x="12" y="8" class="sans" font-size="11" font-weight="500" fill="#cbd5e1">'
            f'{lang["name"]} <tspan class="mono" font-size="10" fill="#64748b">{lang["pct"]}%</tspan>'
            f"</text></g>"
        )

    return "\n        ".join(bars), "\n        ".join(legends)


def render_stack_grid(icons: dict[str, dict[str, str]]) -> str:
    """Render 18 official brand logos in a fixed 9x2 grid (zero overlap guaranteed)."""
    items = [
        ("C++", "cplusplus", "#38bdf8"),
        ("C#", "csharp_custom", "#a855f7"),
        ("Python", "python", "#38bdf8"),
        ("Java", "openjdk", "#f87171"),
        ("TypeScript", "typescript", "#60a5fa"),
        (".NET", "dotnet", "#818cf8"),
        ("Django", "django", "#34d399"),
        ("React", "react", "#61DAFB"),
        ("PostgreSQL", "postgresql", "#60a5fa"),
        ("Docker", "docker", "#2496ED"),
        ("CI/CD", "githubactions", "#2088FF"),
        ("Linux", "linux", "#FCC624"),
        ("Cloudflare", "cloudflare", "#F38020"),
        ("PyTorch", "pytorch", "#EE4C2C"),
        ("TensorFlow", "tensorflow", "#FF6F00"),
        ("OpenCV", "opencv", "#818cf8"),
        ("Scikit-Learn", "scikitlearn", "#F7931E"),
        ("NLP / Signal", "signal_custom", "#c084fc"),
    ]
    cells: list[str] = []
    for idx, (label, key, color) in enumerate(items):
        col = idx % 9
        row = idx // 9
        cx = 44 + col * 89
        cy = row * 48
        if key == "csharp_custom":
            graphic = f'<path d="{CSHARP_PATH}" fill="{color}"/>'
        elif key == "signal_custom":
            graphic = f'<path d="{SIGNAL_PATH}" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
        else:
            d = icons.get(key, {}).get("d", "")
            graphic = f'<path d="{d}" fill="{color}"/>'

        cells.append(
            f'<g transform="translate({cx}, {cy})">'
            f'<rect x="-17" y="-2" width="34" height="30" rx="8" fill="#111827" stroke="#1e293b" stroke-width="1"/>'
            f'<g transform="translate(-10, 3) scale(0.833)">{graphic}</g>'
            f'<text x="0" y="39" text-anchor="middle" class="mono" font-size="9" fill="#94a3b8">{label}</text>'
            f"</g>"
        )
    return "\n      ".join(cells)


def build_profile_svg(stats: dict[str, Any], icons: dict[str, dict[str, str]]) -> str:
    """Assemble the 850x446 unified Bento SVG."""
    lang_bars, lang_legends = render_languages(stats["languages"])
    stack_grid = render_stack_grid(icons)

    return f"""<svg width="850" height="446" viewBox="0 0 850 446" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="accentLine" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#38bdf8"/>
      <stop offset="50%" stop-color="#818cf8"/>
      <stop offset="100%" stop-color="#c084fc"/>
    </linearGradient>
    <linearGradient id="ambientSweep" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.12">
        <animate attributeName="stop-opacity" values="0.06;0.16;0.06" dur="6s" repeatCount="indefinite"/>
      </stop>
      <stop offset="50%" stop-color="#818cf8" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#c084fc" stop-opacity="0.12">
        <animate attributeName="stop-opacity" values="0.14;0.05;0.14" dur="6s" repeatCount="indefinite"/>
      </stop>
    </linearGradient>
    <linearGradient id="shimmerGrad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0"/>
      <stop offset="50%" stop-color="#ffffff" stop-opacity="0.35"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="laptopBeam" x1="0.5" y1="0" x2="0.5" y2="1">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.35"/>
      <stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>
    </linearGradient>
    <radialGradient id="orbCyan" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="orbViolet" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0%" stop-color="#818cf8" stop-opacity="0.20"/>
      <stop offset="100%" stop-color="#818cf8" stop-opacity="0"/>
    </radialGradient>
    <pattern id="subtleDots" width="20" height="20" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="0.85" fill="#334155" opacity="0.45"/>
    </pattern>
    <clipPath id="langBarClip">
      <rect x="0" y="0" width="364" height="8" rx="4"/>
    </clipPath>
    <clipPath id="canvasClip">
      <rect width="850" height="446" rx="16"/>
    </clipPath>
  </defs>

  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
    @keyframes pulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.3; }} }}
    @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
    .pulse {{ animation: pulse 2.2s ease-in-out infinite; }}
    .cursor {{ animation: blink 1s step-end infinite; }}
  </style>

  <g clip-path="url(#canvasClip)">
    <rect width="850" height="446" fill="#070b13"/>
    <rect width="850" height="446" fill="url(#ambientSweep)"/>
    <rect width="850" height="446" fill="url(#subtleDots)"/>

    <!-- Drifting Ambient Orbs -->
    <circle cx="150" cy="80" r="210" fill="url(#orbCyan)">
      <animate attributeName="cx" values="120;230;120" dur="12s" repeatCount="indefinite"/>
      <animate attributeName="cy" values="70;130;70" dur="9s" repeatCount="indefinite"/>
    </circle>
    <circle cx="700" cy="340" r="220" fill="url(#orbViolet)">
      <animate attributeName="cx" values="720;610;720" dur="14s" repeatCount="indefinite"/>
      <animate attributeName="cy" values="350;270;350" dur="10s" repeatCount="indefinite"/>
    </circle>

    <!-- Floating Ambient Particles -->
    <g opacity="0.75">
      <line x1="70" y1="28" x2="175" y2="52" stroke="#38bdf8" stroke-width="0.7" stroke-opacity="0.22"/>
      <line x1="470" y1="22" x2="555" y2="58" stroke="#818cf8" stroke-width="0.7" stroke-opacity="0.22"/>
      <line x1="765" y1="225" x2="825" y2="295" stroke="#c084fc" stroke-width="0.7" stroke-opacity="0.22"/>
      <circle cx="70" cy="28" r="1.8" fill="#38bdf8">
        <animate attributeName="cy" values="28;18;28" dur="4.5s" repeatCount="indefinite"/>
        <animate attributeName="opacity" values="0.2;0.9;0.2" dur="4.5s" repeatCount="indefinite"/>
      </circle>
      <circle cx="175" cy="52" r="1.4" fill="#818cf8">
        <animate attributeName="cy" values="52;62;52" dur="5.2s" repeatCount="indefinite"/>
        <animate attributeName="opacity" values="0.8;0.2;0.8" dur="5.2s" repeatCount="indefinite"/>
      </circle>
      <circle cx="470" cy="22" r="1.6" fill="#c084fc">
        <animate attributeName="cx" values="470;486;470" dur="6s" repeatCount="indefinite"/>
        <animate attributeName="opacity" values="0.3;0.95;0.3" dur="3.8s" repeatCount="indefinite"/>
      </circle>
      <circle cx="825" cy="295" r="1.8" fill="#38bdf8">
        <animate attributeName="cy" values="295;280;295" dur="4.8s" repeatCount="indefinite"/>
        <animate attributeName="opacity" values="0.25;0.9;0.25" dur="4.8s" repeatCount="indefinite"/>
      </circle>
      <circle cx="42" cy="415" r="1.5" fill="#818cf8">
        <animate attributeName="cy" values="415;402;415" dur="5.4s" repeatCount="indefinite"/>
        <animate attributeName="opacity" values="0.2;0.85;0.2" dur="5.4s" repeatCount="indefinite"/>
      </circle>
    </g>

    <!-- CARD 1: HERO IDENTITY (Top-Left: 530x146) -->
    <g transform="translate(12, 12)">
      <rect width="530" height="146" rx="14" fill="#0d1320" fill-opacity="0.88" stroke="#1e293b" stroke-width="1"/>
      <path d="M 14 0.6 L 516 0.6" stroke="url(#accentLine)" stroke-width="2" stroke-linecap="round"/>

      <g transform="translate(24, 20)">
        <rect width="194" height="21" rx="10.5" fill="#111827" stroke="#1f2937" stroke-width="1"/>
        <circle cx="12" cy="10.5" r="3" fill="#22c55e" class="pulse"/>
        <text x="22" y="14" class="mono" font-size="9.5" fill="#94a3b8">SBU // COMPUTER SCIENCE</text>

        <text x="0" y="54" class="sans" font-size="30" font-weight="800" fill="#f8fafc" letter-spacing="-0.6">
          Ali Taherzadeh
        </text>

        <text x="0" y="78" class="sans" font-size="13.5" font-weight="500" fill="#cbd5e1">
          Computer Science Student @ <tspan fill="#38bdf8" font-weight="600">Shahid Beheshti University</tspan>
        </text>

        <text x="0" y="102" class="mono" font-size="11" fill="#64748b">
          $ software engineering · ai &amp; ml · computer vision · nlp<tspan fill="#38bdf8" class="cursor">_</tspan>
        </text>
      </g>
    </g>

    <!-- CARD 2: ANIMATED DEVELOPER AT LAPTOP (Top-Right: 284x146) -->
    <g transform="translate(554, 12)">
      <rect width="284" height="146" rx="14" fill="#0d1320" fill-opacity="0.88" stroke="#1e293b" stroke-width="1"/>

      <text x="26" y="36" class="mono" font-size="13" font-weight="700" fill="#38bdf8">
        {{ }}
        <animateTransform attributeName="transform" type="translate" values="0 0; 0 -5; 0 0" dur="3.4s" repeatCount="indefinite"/>
      </text>
      <text x="228" y="34" class="mono" font-size="12" font-weight="700" fill="#818cf8">
        &lt;/&gt;
        <animateTransform attributeName="transform" type="translate" values="0 -3; 0 3; 0 -3" dur="4s" repeatCount="indefinite"/>
      </text>

      <g transform="translate(52, 10)">
        <polygon points="48,104 132,104 150,36 30,36" fill="url(#laptopBeam)">
          <animate attributeName="opacity" values="0.7;1;0.7" dur="3s" repeatCount="indefinite"/>
        </polygon>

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
          <rect x="16" y="9" width="30" height="3" rx="1.5" fill="#38bdf8">
            <animate attributeName="width" values="18;44;18" dur="2.8s" repeatCount="indefinite"/>
          </rect>
          <rect x="16" y="17" width="46" height="3" rx="1.5" fill="#818cf8">
            <animate attributeName="width" values="46;24;46" dur="3.3s" repeatCount="indefinite"/>
          </rect>
          <rect x="16" y="25" width="36" height="3" rx="1.5" fill="#c084fc">
            <animate attributeName="width" values="22;48;22" dur="2.5s" repeatCount="indefinite"/>
          </rect>
          <circle cx="46" cy="34" r="2" fill="#38bdf8" class="pulse"/>
          <path d="M0,42 L92,42 L98,47 L-6,47 Z" fill="#334155"/>
        </g>

        <g transform="translate(148, 106)">
          <path d="M4,-2 C4,-6 7,-6 7,-10" stroke="#94a3b8" stroke-width="1.2" fill="none" stroke-linecap="round">
            <animate attributeName="opacity" values="0;0.75;0" dur="2.4s" repeatCount="indefinite"/>
            <animateTransform attributeName="transform" type="translate" values="0 2; 0 -5" dur="2.4s" repeatCount="indefinite"/>
          </path>
          <path d="M9,-1 C9,-5 12,-5 12,-9" stroke="#94a3b8" stroke-width="1.2" fill="none" stroke-linecap="round">
            <animate attributeName="opacity" values="0;0.75;0" dur="2.4s" begin="1.1s" repeatCount="indefinite"/>
            <animateTransform attributeName="transform" type="translate" values="0 2; 0 -5" dur="2.4s" begin="1.1s" repeatCount="indefinite"/>
          </path>
          <rect x="0" y="0" width="13" height="15" rx="2.5" fill="#151f32" stroke="#475569" stroke-width="1.1"/>
          <path d="M13,4 C17,4 17,11 13,11" stroke="#475569" stroke-width="1.2" fill="none"/>
        </g>

        <line x1="12" y1="127" x2="174" y2="127" stroke="#1e293b" stroke-width="1.4" stroke-linecap="round"/>
      </g>
    </g>

    <!-- CARD 3: GITHUB METRICS WITH ICONS (Middle-Left: 410x118) -->
    <g transform="translate(12, 170)">
      <rect width="410" height="118" rx="14" fill="#0d1320" fill-opacity="0.88" stroke="#1e293b" stroke-width="1"/>
      <text x="20" y="23" class="mono" font-size="10" font-weight="700" fill="#64748b" letter-spacing="1.2">GITHUB METRICS</text>

      <g transform="translate(20, 36)">
        <rect width="26" height="26" rx="7" fill="#111c2d" stroke="#1e3a5f" stroke-width="1"/>
        <circle cx="13" cy="13" r="3" stroke="#38bdf8" stroke-width="1.5" fill="none"/>
        <path d="M6 13h4M16 13h4" stroke="#38bdf8" stroke-width="1.5" stroke-linecap="round"/>
        <text x="36" y="12" class="sans" font-size="17" font-weight="700" fill="#f8fafc">{stats["contributions"]}</text>
        <text x="36" y="25" class="mono" font-size="9.5" fill="#38bdf8">Contributions</text>

        <g transform="translate(195, 0)">
          <rect width="26" height="26" rx="7" fill="#161830" stroke="#312e81" stroke-width="1"/>
          <path d="M13.5 6.5c0 3-3 4.2-3 7.2a3.5 3.5 0 0 0 7 0c0-2.4-1.5-4.2-4-7.2z" stroke="#818cf8" stroke-width="1.4" fill="none"/>
          <text x="36" y="12" class="sans" font-size="17" font-weight="700" fill="#f8fafc">{stats["current_streak"]}d</text>
          <text x="36" y="25" class="mono" font-size="9.5" fill="#818cf8">Current Streak</text>
        </g>
      </g>

      <g transform="translate(20, 76)">
        <rect width="26" height="26" rx="7" fill="#1e1530" stroke="#4c1d95" stroke-width="1"/>
        <path d="M9 8h8v3.5a4 4 0 0 1-8 0V8zm4 7.5v3m-3 0h6" stroke="#c084fc" stroke-width="1.4" stroke-linecap="round" fill="none"/>
        <text x="36" y="12" class="sans" font-size="17" font-weight="700" fill="#f8fafc">{stats["longest_streak"]}d</text>
        <text x="36" y="25" class="mono" font-size="9.5" fill="#c084fc">Best Streak</text>

        <g transform="translate(195, 0)">
          <rect width="26" height="26" rx="7" fill="#0f2321" stroke="#065f46" stroke-width="1"/>
          <path d="M8.5 7.5h9a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1h-9a1 1 0 0 1-1-1v-9a1 1 0 0 1 1-1zm0 8.5h10" stroke="#34d399" stroke-width="1.3" fill="none"/>
          <text x="36" y="12" class="sans" font-size="17" font-weight="700" fill="#f8fafc">{stats["repos"]}</text>
          <text x="36" y="25" class="mono" font-size="9.5" fill="#34d399">Public Repos</text>
        </g>
      </g>
    </g>

    <!-- CARD 4: TOP LANGUAGES WITH SHIMMER BAR (Middle-Right: 404x118) -->
    <g transform="translate(434, 170)">
      <rect width="404" height="118" rx="14" fill="#0d1320" fill-opacity="0.88" stroke="#1e293b" stroke-width="1"/>
      <text x="20" y="23" class="mono" font-size="10" font-weight="700" fill="#64748b" letter-spacing="1.2">TOP LANGUAGES</text>
      <text x="384" y="23" text-anchor="end" class="mono" font-size="10" fill="#475569">@alithz-pro</text>

      <g transform="translate(20, 38)" clip-path="url(#langBarClip)">
        {lang_bars}
        <rect x="-80" y="0" width="80" height="8" fill="url(#shimmerGrad)">
          <animate attributeName="x" values="-80;420" dur="3.2s" repeatCount="indefinite"/>
        </rect>
      </g>

      <g transform="translate(20, 62)">
        {lang_legends}
      </g>
    </g>

    <!-- CARD 5: TECH STACK & AI DOMAINS — FIXED 9x2 GRID WITH OFFICIAL LOGOS (Bottom: 826x134) -->
    <g transform="translate(12, 300)">
      <rect width="826" height="134" rx="14" fill="#0d1320" fill-opacity="0.88" stroke="#1e293b" stroke-width="1"/>
      <text x="20" y="23" class="mono" font-size="10" font-weight="700" fill="#64748b" letter-spacing="1.2">TECH STACK &amp; AI DOMAINS</text>
      <text x="806" y="23" text-anchor="end" class="mono" font-size="9.5" fill="#475569">SQL Server · LLMs · Data Science · Signal Processing</text>

      <g transform="translate(12, 34)">
        {stack_grid}
      </g>
    </g>
  </g>
</svg>
"""


def build_contact_button(filename: str, path_d: str, color: str, label: str, width: int = 276) -> None:
    """Write a clean, matching dark-glass contact button with official undistorted logo and user ID."""
    svg = f"""<svg width="{width}" height="42" viewBox="0 0 {width} 42" fill="none" xmlns="http://www.w3.org/2000/svg">
  <rect x="0.75" y="0.75" width="{width - 1.5}" height="40.5" rx="11" fill="#0d1320" stroke="#1e293b" stroke-width="1.2"/>
  <g transform="translate(20, 11) scale(0.833)">
    <path d="{path_d}" fill="{color}"/>
  </g>
  <text x="52" y="25.5" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="12.5" font-weight="600" fill="#e2e8f0">{label}</text>
</svg>
"""
    (ASSETS_DIR / filename).write_text(svg, encoding="utf-8")


def main() -> None:
    icons = load_icons()
    stats = fetch_github_stats(USERNAME, TOKEN)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    (ASSETS_DIR / "profile.svg").write_text(build_profile_svg(stats, icons), encoding="utf-8")

    build_contact_button("btn-linkedin.svg", LINKEDIN_PATH, "#0A66C2", "in/alithz-pro", width=265)
    build_contact_button(
        "btn-telegram.svg",
        icons.get("telegram", {}).get("d", ""),
        "#26A5E4",
        "t.me/alithz-pro",
        width=265,
    )
    build_contact_button(
        "btn-email.svg",
        icons.get("gmail", {}).get("d", ""),
        "#EA4335",
        "alithz.pro@gmail.com",
        width=290,
    )
    print(f"Generated profile.svg and contact buttons for {USERNAME}: {stats}")


if __name__ == "__main__":
    main()
