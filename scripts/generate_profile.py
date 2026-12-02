"""Generate unified animated Bento profile.svg (with 3D Neural Core) + 4-slice footer."""

from __future__ import annotations

import json
import math
import os
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

USERNAME = os.environ.get("GITHUB_REPOSITORY_OWNER", "alithz-pro")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT_DIR / "assets"
SKILLICONS_CACHE = Path(__file__).resolve().parent / "skillicons_cache.json"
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

TECH_KEYS = [
    "cpp", "cs", "py", "java", "js", "ts", "dotnet", "django", "react", "postgres",
    "docker", "githubactions", "linux", "nginx", "cloudflare", "pytorch", "tensorflow", "opencv", "sklearn", "matlab",
]


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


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


def _rot_project(
    pt: tuple[float, float, float],
    ay: float,
    ax: float,
    az: float,
    scale: float,
    cx: float = 142.0,
    cy: float = 73.0,
    cam_d: float = 4.2,
) -> tuple[float, float, float]:
    """Rotate 3D point (Y, X, Z) and apply perspective projection."""
    x, y, z = pt
    # Rotate around Y
    cy_r, sy_r = math.cos(ay), math.sin(ay)
    x, z = x * cy_r + z * sy_r, -x * sy_r + z * cy_r
    # Rotate around X
    cx_r, sx_r = math.cos(ax), math.sin(ax)
    y, z = y * cx_r - z * sx_r, y * sx_r + z * cx_r
    # Rotate around Z
    cz_r, sz_r = math.cos(az), math.sin(az)
    x, y = x * cz_r - y * sz_r, x * sz_r + y * cz_r

    persp = cam_d / (cam_d - z)
    return cx + x * scale * persp, cy + y * scale * persp, z


def render_3d_neural_core() -> str:
    """Render a 60fps Three.js-style 3D rotating icosahedron + inner octahedron + orbital rings."""
    phi = (1.0 + math.sqrt(5.0)) / 2.0
    norm = math.sqrt(1.0 + phi * phi)
    raw_ico = [
        (-1, phi, 0), (1, phi, 0), (-1, -phi, 0), (1, -phi, 0),
        (0, -1, phi), (0, 1, phi), (0, -1, -phi), (0, 1, -phi),
        (phi, 0, -1), (phi, 0, 1), (-phi, 0, -1), (-phi, 0, 1),
    ]
    ico_verts = [(x / norm, y / norm, z / norm) for x, y, z in raw_ico]
    ico_edges = [
        (i, j)
        for i in range(len(ico_verts))
        for j in range(i + 1, len(ico_verts))
        if math.dist(ico_verts[i], ico_verts[j]) < 1.15
    ]

    oct_verts = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
    oct_edges = [
        (i, j)
        for i in range(len(oct_verts))
        for j in range(i + 1, len(oct_verts))
        if math.dist(oct_verts[i], oct_verts[j]) < 1.5
    ]

    n_frames = 36
    dur = "10s"
    elements: list[str] = []

    # Precompute 36 seamless frames (0 -> 2*pi)
    ico_frames = []
    oct_frames = []
    for f in range(n_frames + 1):
        t = (f / n_frames) * 2.0 * math.pi
        ax_ico = 0.36 + 0.14 * math.sin(t)
        az_ico = 0.18 * math.cos(t)
        ico_frames.append([_rot_project(v, t, ax_ico, az_ico, scale=41.0) for v in ico_verts])
        oct_frames.append([_rot_project(v, -t, -0.45, 0.25, scale=22.0) for v in oct_verts])

    # Outer 3D Icosahedron edges (depth-shaded opacity)
    for i, j in ico_edges:
        x1s = ";".join(f"{fr[i][0]:.1f}" for fr in ico_frames)
        y1s = ";".join(f"{fr[i][1]:.1f}" for fr in ico_frames)
        x2s = ";".join(f"{fr[j][0]:.1f}" for fr in ico_frames)
        y2s = ";".join(f"{fr[j][1]:.1f}" for fr in ico_frames)
        ops = ";".join(
            f"{max(0.16, min(0.92, 0.48 + ((fr[i][2] + fr[j][2]) * 0.28))):.2f}"
            for fr in ico_frames
        )
        elements.append(
            f'<line x1="{ico_frames[0][i][0]:.1f}" y1="{ico_frames[0][i][1]:.1f}" '
            f'x2="{ico_frames[0][j][0]:.1f}" y2="{ico_frames[0][j][1]:.1f}" '
            f'stroke="#38bdf8" stroke-width="1.05" stroke-linecap="round">'
            f'<animate attributeName="x1" values="{x1s}" dur="{dur}" repeatCount="indefinite"/>'
            f'<animate attributeName="y1" values="{y1s}" dur="{dur}" repeatCount="indefinite"/>'
            f'<animate attributeName="x2" values="{x2s}" dur="{dur}" repeatCount="indefinite"/>'
            f'<animate attributeName="y2" values="{y2s}" dur="{dur}" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="{ops}" dur="{dur}" repeatCount="indefinite"/>'
            f"</line>"
        )

    # Inner counter-rotating Octahedron edges
    for i, j in oct_edges:
        x1s = ";".join(f"{fr[i][0]:.1f}" for fr in oct_frames)
        y1s = ";".join(f"{fr[i][1]:.1f}" for fr in oct_frames)
        x2s = ";".join(f"{fr[j][0]:.1f}" for fr in oct_frames)
        y2s = ";".join(f"{fr[j][1]:.1f}" for fr in oct_frames)
        elements.append(
            f'<line x1="{oct_frames[0][i][0]:.1f}" y1="{oct_frames[0][i][1]:.1f}" '
            f'x2="{oct_frames[0][j][0]:.1f}" y2="{oct_frames[0][j][1]:.1f}" '
            f'stroke="#a855f7" stroke-width="1.15" stroke-opacity="0.72" stroke-linecap="round">'
            f'<animate attributeName="x1" values="{x1s}" dur="{dur}" repeatCount="indefinite"/>'
            f'<animate attributeName="y1" values="{y1s}" dur="{dur}" repeatCount="indefinite"/>'
            f'<animate attributeName="x2" values="{x2s}" dur="{dur}" repeatCount="indefinite"/>'
            f'<animate attributeName="y2" values="{y2s}" dur="{dur}" repeatCount="indefinite"/>'
            f"</line>"
        )

    # Outer 3D Icosahedron glowing vertices
    for i in range(len(ico_verts)):
        cxs = ";".join(f"{fr[i][0]:.1f}" for fr in ico_frames)
        cys = ";".join(f"{fr[i][1]:.1f}" for fr in ico_frames)
        rs = ";".join(f"{max(1.3, min(3.1, 2.1 + fr[i][2] * 0.8)):.2f}" for fr in ico_frames)
        ops = ";".join(f"{max(0.25, min(1.0, 0.58 + fr[i][2] * 0.4)):.2f}" for fr in ico_frames)
        elements.append(
            f'<circle cx="{ico_frames[0][i][0]:.1f}" cy="{ico_frames[0][i][1]:.1f}" r="2.2" fill="#e0f2fe">'
            f'<animate attributeName="cx" values="{cxs}" dur="{dur}" repeatCount="indefinite"/>'
            f'<animate attributeName="cy" values="{cys}" dur="{dur}" repeatCount="indefinite"/>'
            f'<animate attributeName="r" values="{rs}" dur="{dur}" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="{ops}" dur="{dur}" repeatCount="indefinite"/>'
            f"</circle>"
        )

    # Two tilted 3D orbital rings + orbiting satellite nodes
    sat_configs = [
        (0.0, "#38bdf8", "6.5s", 0.32, 0.45),
        (math.pi, "#c084fc", "6.5s", 0.32, 0.45),
        (0.5 * math.pi, "#818cf8", "8.5s", -0.38, -0.52),
        (1.5 * math.pi, "#34d399", "8.5s", -0.38, -0.52),
    ]
    for phase, color, s_dur, tilt_x, tilt_z in sat_configs:
        s_pts = []
        for f in range(n_frames + 1):
            ang = phase + (f / n_frames) * 2.0 * math.pi
            px, py, pz = _rot_project(
                (math.cos(ang), 0.0, math.sin(ang)),
                0.0,
                tilt_x,
                tilt_z,
                scale=57.0,
            )
            s_pts.append((px, py, pz))
        cxs = ";".join(f"{p[0]:.1f}" for p in s_pts)
        cys = ";".join(f"{p[1]:.1f}" for p in s_pts)
        rs = ";".join(f"{max(1.6, min(3.2, 2.3 + p[2] * 0.7)):.2f}" for p in s_pts)
        ops = ";".join(f"{max(0.25, min(1.0, 0.6 + p[2] * 0.4)):.2f}" for p in s_pts)
        elements.append(
            f'<circle cx="{s_pts[0][0]:.1f}" cy="{s_pts[0][1]:.1f}" r="2.4" fill="{color}">'
            f'<animate attributeName="cx" values="{cxs}" dur="{s_dur}" repeatCount="indefinite"/>'
            f'<animate attributeName="cy" values="{cys}" dur="{s_dur}" repeatCount="indefinite"/>'
            f'<animate attributeName="r" values="{rs}" dur="{s_dur}" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="{ops}" dur="{s_dur}" repeatCount="indefinite"/>'
            f"</circle>"
        )

    return "\n      ".join(elements)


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


def render_skill_grid(skillicons: dict[str, Any]) -> str:
    """Embed 20 authentic multi-color skill-icons in a symmetrical 10x2 grid."""
    nodes: list[str] = []
    for idx, key in enumerate(TECH_KEYS):
        info = skillicons.get(key)
        if not info:
            continue
        col = idx % 10
        row = idx // 10
        x = 24 + col * 82
        y = row * 46
        vb = info["viewBox"]
        label = info["label"]
        inner = info["inner"]
        nodes.append(
            f'<g><title>{label}</title>'
            f'<svg x="{x}" y="{y}" width="36" height="36" viewBox="{vb}">{inner}</svg>'
            f"</g>"
        )
    return "\n        ".join(nodes)


def build_profile_svg(stats: dict[str, Any], skillicons: dict[str, Any]) -> str:
    """Assemble the 850x436 unified Bento SVG with 3D Neural Core."""
    lang_bars, lang_legends = render_languages(stats["languages"])
    skill_grid = render_skill_grid(skillicons)
    neural_core_3d = render_3d_neural_core()

    return f"""<svg width="850" height="436" viewBox="0 0 850 436" fill="none" xmlns="http://www.w3.org/2000/svg">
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
    <radialGradient id="coreGlow" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.34"/>
      <stop offset="55%" stop-color="#818cf8" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="#0d1320" stop-opacity="0"/>
    </radialGradient>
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
      <path d="M16,0 H834 A16,16 0 0 1 850,16 V436 H0 V16 A16,16 0 0 1 16,0 Z"/>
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
    <rect width="850" height="436" fill="#070b13"/>
    <rect width="850" height="436" fill="url(#ambientSweep)"/>
    <rect width="850" height="436" fill="url(#subtleDots)"/>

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

    <!-- CARD 2: 3D ROTATING NEURAL CORE & ORBITAL RINGS (Top-Right: 284x146) -->
    <g transform="translate(554, 12)">
      <rect width="284" height="146" rx="14" fill="#0d1320" fill-opacity="0.88" stroke="#1e293b" stroke-width="1"/>

      <!-- Subtle Core Radial Glow & Orbital Ellipses -->
      <circle cx="142" cy="73" r="64" fill="url(#coreGlow)"/>
      <ellipse cx="142" cy="73" rx="58" ry="18" transform="rotate(-24 142 73)" stroke="#38bdf8" stroke-width="0.7" stroke-opacity="0.26" stroke-dasharray="3 3" fill="none"/>
      <ellipse cx="142" cy="73" rx="58" ry="18" transform="rotate(28 142 73)" stroke="#818cf8" stroke-width="0.7" stroke-opacity="0.26" stroke-dasharray="3 3" fill="none"/>

      <!-- Corner HUD Telemetry -->
      <text x="16" y="21" class="mono" font-size="8.5" fill="#475569" letter-spacing="1">3D // NEURAL.CORE</text>
      <circle cx="264" cy="18" r="2.2" fill="#38bdf8" class="pulse"/>
      <text x="16" y="133" class="mono" font-size="8.5" fill="#475569">AI · CV · NLP</text>
      <text x="268" y="133" text-anchor="end" class="mono" font-size="8.5" fill="#475569">SBU.CS</text>

      <!-- True 3D Projected Rotating Wireframe & Satellites -->
      {neural_core_3d}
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

    <!-- CARD 5: TECH STACK & AI DOMAINS — SYMMETRICAL 10x2 AUTHENTIC SKILL-ICONS (Bottom: 826x130) -->
    <g transform="translate(12, 300)">
      <rect width="826" height="130" rx="14" fill="#0d1320" fill-opacity="0.88" stroke="#1e293b" stroke-width="1"/>
      <text x="20" y="23" class="mono" font-size="10" font-weight="700" fill="#64748b" letter-spacing="1.2">TECH STACK &amp; AI DOMAINS</text>
      <text x="806" y="23" text-anchor="end" class="mono" font-size="9.5" fill="#475569">SQL Server · NLP &amp; LLMs · Data Science · Signal Processing</text>

      <g transform="translate(0, 36)">
        {skill_grid}
      </g>
    </g>
  </g>
</svg>
"""


def build_footer_slices(skillicons: dict[str, Any], simpleicons: dict[str, Any]) -> None:
    """Generate 4 seamless footer slices: quote + CONTACT label on left, 3 well-spaced social icons on right."""
    telegram_d = simpleicons.get("telegram", {}).get("d", "")
    telegram_icon = (
        '<rect width="256" height="256" rx="60" fill="#242938"/>'
        f'<g transform="translate(48, 48) scale(6.667)"><path d="{telegram_d}" fill="#26A5E4"/></g>'
    )
    li = skillicons["linkedin"]
    gm = skillicons["gmail"]

    quote_svg = """<svg width="598" height="62" viewBox="0 0 598 62" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <pattern id="subtleDots" width="20" height="20" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="0.85" fill="#334155" opacity="0.45"/>
    </pattern>
    <linearGradient id="footerGlow" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.07"/>
      <stop offset="100%" stop-color="#818cf8" stop-opacity="0.05"/>
    </linearGradient>
    <clipPath id="sliceClip">
      <path d="M0,0 H598 V62 H16 A16,16 0 0 1 0,46 Z"/>
    </clipPath>
  </defs>
  <g clip-path="url(#sliceClip)">
    <rect width="598" height="62" fill="#070b13"/>
    <rect width="598" height="62" fill="url(#footerGlow)"/>
    <rect width="598" height="62" fill="url(#subtleDots)"/>
    <circle cx="14" cy="31" r="2.2" fill="#38bdf8" opacity="0.8">
      <animate attributeName="opacity" values="0.3;0.95;0.3" dur="3.5s" repeatCount="indefinite"/>
    </circle>
    <text x="24" y="34.5" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="10" fill="#64748b">
      // <tspan fill="#94a3b8" font-style="italic">"Comprehensiveness is the enemy of comprehensibility."</tspan> <tspan fill="#64748b">— M. Fowler</tspan>
    </text>
    <text x="576" y="34.5" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="10" font-weight="700" fill="#64748b" letter-spacing="1.4">CONTACT</text>
    <line x1="590" y1="18" x2="590" y2="44" stroke="#1e293b" stroke-width="1"/>
  </g>
</svg>
"""
    (ASSETS_DIR / "footer-quote.svg").write_text(quote_svg, encoding="utf-8")

    icon_slices = [
        ("footer-linkedin.svg", "M0,0 H84 V62 H0 Z", "LinkedIn (in/alithz-pro)", li["viewBox"], li["inner"], ""),
        ("footer-telegram.svg", "M0,0 H84 V62 H0 Z", "Telegram (t.me/alithz-pro)", "0 0 256 256", telegram_icon, ""),
        (
            "footer-email.svg",
            "M0,0 H84 V46 A16,16 0 0 1 68,62 H0 Z",
            "Email (alithz.pro@gmail.com)",
            gm["viewBox"],
            gm["inner"],
            '<circle cx="72" cy="14" r="1.4" fill="#c084fc"><animate attributeName="opacity" values="0.25;0.9;0.25" dur="4.6s" repeatCount="indefinite"/></circle>',
        ),
    ]

    for fname, clip_d, title, vb, inner, particle in icon_slices:
        svg = f"""<svg width="84" height="62" viewBox="0 0 84 62" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <pattern id="subtleDots" width="20" height="20" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="0.85" fill="#334155" opacity="0.45"/>
    </pattern>
    <linearGradient id="footerGlow" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#818cf8" stop-opacity="0.05"/>
      <stop offset="100%" stop-color="#c084fc" stop-opacity="0.08"/>
    </linearGradient>
    <clipPath id="sliceClip">
      <path d="{clip_d}"/>
    </clipPath>
  </defs>
  <g clip-path="url(#sliceClip)">
    <rect width="84" height="62" fill="#070b13"/>
    <rect width="84" height="62" fill="url(#footerGlow)"/>
    <rect width="84" height="62" fill="url(#subtleDots)"/>
    {particle}
    <g><title>{title}</title>
      <svg x="24" y="13" width="36" height="36" viewBox="{vb}">{inner}</svg>
    </g>
  </g>
</svg>
"""
        (ASSETS_DIR / fname).write_text(svg, encoding="utf-8")


def main() -> None:
    skillicons = load_json(SKILLICONS_CACHE)
    simpleicons = load_json(ICONS_CACHE)
    stats = fetch_github_stats(USERNAME, TOKEN)

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    (ASSETS_DIR / "profile.svg").write_text(build_profile_svg(stats, skillicons), encoding="utf-8")
    build_footer_slices(skillicons, simpleicons)
    print(f"Generated 3D neural-core profile.svg and 4-slice footer for {USERNAME}: {stats}")


if __name__ == "__main__":
    main()
