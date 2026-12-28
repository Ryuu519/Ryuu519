import argparse
import html
import json
import os
import textwrap
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

# ---------------- CONFIG ----------------
USERNAME = "ryuu519"
OUT_DIR = Path("assets")
CARD_WIDTH = 700  # Shared width for hero, stack, activity, and dividers

# Halftone dot-matrix hero settings
DOT_COLS = 64         # Horizontal dot resolution (56-72 works well)
DOT_CUTOFF = 0.14     # Higher = cleaner background | Lower = keeps faint lines
INVERT = True         # True for dark lineart on a light background
EDGES = False         # True to extract outlines only (great for filled art like Kuromi)
COL_GAP = 34          # Horizontal gap between the artwork and neofetch info

TITLE_USER = "ryuu519"
TITLE_HOST = "github"
INFO_LINES = [
    ("Name",  "Adrian Rusu"),
    ("Study", "CS @ FMI UniBuc"),
    ("Stack", "Go · C++ · Python · SQL"),
    ("Focus", "Backend, Systems & Game Dev"),
    ("Build", "RPMFanatics · MiniRPG"),
    ("Also",  "Platformer_DMC_Inspired"),
    ("Mood",  "caffeine & clean builds"),
]

# Tool pills shown at the bottom of the stack card
TOOL_TAGS = ["Go · Gin · GORM", "C++20 · CMake", "Python", "Oracle SQL", "Bash", "Git"]

# Fallback language weights used only if GitHub API is unreachable or rate-limited
FALLBACK_LANGS = [
    ("Python", 35),
    ("C++", 30),
    ("Go", 22),
    ("Shell", 8),
    ("SQL", 5),
]

# Featured 2x2 project cards (fallback metadata used if API description is empty/offline)
FEATURED_REPOS = [
    {
        "slug": "rpmfanatics",
        "repo": "RPMFanatics-Virtual-Garage",
        "url": "https://github.com/Ryuu519/RPMFanatics-Virtual-Garage",
        "lang": "Go",
        "tag": "Gin · GORM · JWT",
        "desc": "Virtual Garage and Car Meet web app in Go (Gin & GORM) with build tracking and JWT-based RBAC.",
    },
    {
        "slug": "minirpg",
        "repo": "MiniRPG",
        "url": "https://github.com/Ryuu519/MiniRPG",
        "lang": "C++",
        "tag": "C++20 · CMake",
        "desc": "Small RPG in C++ for learning game development architecture and OOP design.",
    },
    {
        "slug": "dmc",
        "repo": "Platformer_DMC_Inspired",
        "url": "https://github.com/Ryuu519/Platformer_DMC_Inspired",
        "lang": "C++",
        "tag": "SFML · CMake",
        "desc": "2D Devil May Cry-inspired platformer built in C++ with SFML and CMake.",
    },
    {
        "slug": "dsa",
        "repo": "Data-Structures",
        "url": "https://github.com/Ryuu519/Data-Structures",
        "lang": "Python",
        "tag": "Algorithms",
        "desc": "Implementations of core data structures and classic algorithms in Python.",
    },
]

# Replace "bg" with "transparent" if you want no solid card background
THEMES = {
    "dark": {
        "bg": "#0d1117",
        "surface": "#161b22",
        "border": "#30363d",
        "header_line": "#21262d",
        "header_text": "#8b949e",
        "muted": "#8b949e",
        "grad": ("#ff7edb", "#bd93f9", "#56d4dd"),
        "title": "#ff7edb",
        "at": "#8b949e",
        "host": "#56d4dd",
        "divider": "#30363d",
        "key": "#bd93f9",
        "val": "#e6edf3",
        "swatches": ["#ff7edb", "#e985e5", "#d38cef", "#bd93f9", "#9ba9f0", "#78bee6", "#56d4dd"],
        "lang_colors": ["#ff7edb", "#bd93f9", "#818cf8", "#60a5fa", "#56d4dd", "#a78bfa"],
        "heat": ["#161b22", "#3b235c", "#7c3aed", "#bd93f9", "#56d4dd"],
        "pill_bg": "#1f1a30",
        "pill_border": "#3e3263",
        "pill_text": "#d8b4fe",
    },
    "light": {
        "bg": "#f6f8fa",
        "surface": "#e5e9f0",
        "border": "#d0d7de",
        "header_line": "#d0d7de",
        "header_text": "#57606a",
        "muted": "#57606a",
        "grad": ("#db2777", "#6d28d9", "#0284c7"),
        "title": "#be185d",
        "at": "#57606a",
        "host": "#0369a1",
        "divider": "#d0d7de",
        "key": "#6d28d9",
        "val": "#1f2328",
        "swatches": ["#db2777", "#b62798", "#9228b8", "#6d28d9", "#4947d3", "#2665cd", "#0284c7"],
        "lang_colors": ["#db2777", "#7c3aed", "#6366f1", "#2563eb", "#0284c7", "#9333ea"],
        "heat": ["#e5e9f0", "#f5d0fe", "#c084fc", "#6d28d9", "#0284c7"],
        "pill_bg": "#f3e8ff",
        "pill_border": "#d8b4fe",
        "pill_text": "#6d28d9",
    },
}
# ----------------------------------------

FONT_STACK = "'JetBrains Mono', 'Fira Code', 'Cascadia Mono', 'DejaVu Sans Mono', Consolas, monospace"

LEVEL_MAP = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}


def api_get_json(url: str, token: str | None = None) -> tuple[dict | list | None, int | None]:
    """Perform a simple GitHub REST GET request and return (payload, http_status)."""
    headers = {
        "User-Agent": f"{USERNAME}-profile-generator",
        "Accept": "application/vnd.github+json",
    }
    if token:
        headers["Authorization"] = f"bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            return json.loads(resp.read().decode("utf-8")), resp.status
    except urllib.error.HTTPError as exc:
        print(f"Warning: REST request failed ({url}): HTTP {exc.code} {exc.reason}")
        return None, exc.code
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"Warning: REST request failed ({url}): {exc}")
        return None, None


def fetch_github_data(token: str | None) -> tuple[dict | None, list[dict], dict[str, int]]:
    """Fetch public profile, repositories, and aggregated language bytes."""
    profile, status = api_get_json(f"https://api.github.com/users/{USERNAME}", token)
    if status in (403, 429):
        print("Skipping remaining GitHub REST requests (rate limited); using fallback data.")
        return None, [], {}
    if not isinstance(profile, dict):
        profile = None

    repos_raw, status = api_get_json(
        f"https://api.github.com/users/{USERNAME}/repos?per_page=100&sort=pushed", token
    )
    if status in (403, 429):
        print("Skipping remaining GitHub REST requests (rate limited); using fallback data.")
        return profile, [], {}
    repos = (
        [r for r in repos_raw if isinstance(r, dict) and not r.get("fork")]
        if isinstance(repos_raw, list)
        else []
    )

    lang_bytes: dict[str, int] = {}
    for repo in repos:
        # Skip profile README repo or entries without a languages URL
        langs_url = repo.get("languages_url")
        if not langs_url or repo.get("name", "").lower() == USERNAME.lower():
            continue
        langs, status = api_get_json(langs_url, token)
        if status in (403, 429):
            print("Stopping language fetch early (rate limited); using fallback language weights.")
            lang_bytes = {}
            break
        if isinstance(langs, dict):
            for name, size in langs.items():
                lang_bytes[name] = lang_bytes.get(name, 0) + int(size)

    return profile, repos, lang_bytes


def fetch_contributions_graphql(token: str) -> dict | None:
    """Fetch real 52-week contribution calendar via GitHub GraphQL API."""
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
                contributionLevel
              }
            }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "User-Agent": f"{USERNAME}-profile-generator",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    except (urllib.error.URLError, TimeoutError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"Warning: GraphQL contributions fetch failed: {exc}")
        return None


def compute_streaks(weeks: list[dict]) -> tuple[int, int]:
    """Return (current_streak, longest_streak) across all provided calendar weeks."""
    days = [d for w in weeks for d in w.get("contributionDays", [])]
    days.sort(key=lambda d: d["date"])

    longest = 0
    running = 0
    for d in days:
        if d.get("contributionCount", 0) > 0:
            running += 1
            longest = max(longest, running)
        else:
            running = 0

    current = 0
    if days:
        today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        idx = len(days) - 1
        # Do not break the streak if today has 0 commits yet
        if days[idx]["date"] == today_str and days[idx].get("contributionCount", 0) == 0:
            idx -= 1
        while idx >= 0 and days[idx].get("contributionCount", 0) > 0:
            current += 1
            idx -= 1

    return current, longest


def terminal_frame(width: int, height: int, title_suffix: str, theme: dict) -> str:
    """Return the shared rounded terminal window frame and macOS-style header dots."""
    return f"""  <rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="12" fill="{theme['bg']}" stroke="{theme['border']}" stroke-width="1.5" />
  <circle cx="22" cy="17" r="5" fill="#ff5f56" />
  <circle cx="40" cy="17" r="5" fill="#ffbd2e" />
  <circle cx="58" cy="17" r="5" fill="#27c93f" />
  <text x="{width // 2}" y="21" text-anchor="middle" class="header">{html.escape(TITLE_USER)}@{html.escape(TITLE_HOST)} — {html.escape(title_suffix)}</text>
  <line x1="1" y1="34" x2="{width - 1}" y2="34" stroke="{theme['header_line']}" stroke-width="1" />"""


def image_to_dot_grid(
    path: Path,
    dot_cols: int = DOT_COLS,
    cutoff: float = DOT_CUTOFF,
) -> tuple[list[tuple[int, int, float]], int, int]:
    """Convert an image into a normalized halftone dot grid (col, row, intensity)."""
    # Imported lazily so GitHub Actions can run with --skip-hero without installing Pillow
    from PIL import Image, ImageFilter, ImageOps

    raw = Image.open(path).convert("RGBA")
    bg_rgba = (0, 0, 0, 255) if (not INVERT and not EDGES) else (255, 255, 255, 255)
    bg = Image.new("RGBA", raw.size, bg_rgba)
    img = Image.alpha_composite(bg, raw).convert("L")

    if EDGES:
        # Extract outlines before downscaling so thin features survive
        edge_w = max(dot_cols * 4, 240)
        edge_h = max(8, round(edge_w * (img.height / img.width)))
        img = img.resize((edge_w, edge_h), Image.Resampling.LANCZOS)
        img = img.filter(ImageFilter.FIND_EDGES)
        # Crop the unprocessed outer pixels left by Pillow's FIND_EDGES kernel
        img = img.crop((2, 2, img.width - 2, img.height - 2))
        img = ImageOps.autocontrast(img, cutoff=2)
    elif INVERT:
        img = ImageOps.invert(img)

    dot_rows = max(8, round(dot_cols * (img.height / img.width)))
    img = img.resize((dot_cols, dot_rows), Image.Resampling.LANCZOS)
    pixels = img.load()

    dots: list[tuple[int, int, float]] = []
    for y in range(dot_rows):
        for x in range(dot_cols):
            raw_val = pixels[x, y] / 255.0
            if raw_val > cutoff:
                norm = min(1.0, (raw_val - cutoff) / (1.0 - cutoff))
                dots.append((x, y, norm))
    return dots, dot_cols, dot_rows


def render_hero_dots_svg(
    dots: list[tuple[int, int, float]],
    dot_cols: int,
    dot_rows: int,
    theme: dict,
) -> str:
    """Build the top terminal neofetch card using evenly spaced SVG halftone circles."""
    pad_y = 22
    header_h = 34
    info_font_size = 13
    info_line_h = 22
    info_col_w = 330

    # Keep the artwork cleanly proportioned inside the shared 700px card width
    max_art_w, max_art_h = 268.0, 272.0
    step = min(max_art_w / dot_cols, max_art_h / dot_rows)
    art_w = dot_cols * step
    art_h = dot_rows * step

    info_total_h = (len(INFO_LINES) + 3) * info_line_h
    content_h = max(int(art_h) + 1, info_total_h)

    svg_w = max(CARD_WIDTH, int(26 + art_w + COL_GAP + info_col_w + 26))
    svg_h = header_h + pad_y + content_h + pad_y

    block_w = art_w + COL_GAP + info_col_w
    art_x = (svg_w - block_w) / 2
    info_x = art_x + art_w + COL_GAP

    content_top = header_h + pad_y
    art_start_y = content_top + (content_h - art_h) / 2
    info_start_y = content_top + (content_h - info_total_h) / 2
    g0, g1, g2 = theme["grad"]

    dot_nodes = []
    for x, y, intensity in dots:
        cx = art_x + (x + 0.5) * step
        cy = art_start_y + (y + 0.5) * step
        # Variable radius preserves anti-aliased thin lines (eyes, mouth, accessories)
        r = step * (0.17 + 0.27 * (intensity ** 0.75))
        dot_nodes.append(f'    <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.2f}" />')

    y_cursor = info_start_y + info_font_size
    info_nodes = [
        f'    <text x="{info_x:.1f}" y="{y_cursor:.1f}" class="mono" xml:space="preserve">'
        f'<tspan class="title">{html.escape(TITLE_USER)}</tspan>'
        f'<tspan class="at">@</tspan>'
        f'<tspan class="host">{html.escape(TITLE_HOST)}</tspan>'
        f'<tspan class="cursor"> ▌<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;0.49;0.5;1" dur="1.1s" repeatCount="indefinite" /></tspan>'
        f'</text>'
    ]
    y_cursor += info_line_h
    info_nodes.append(
        f'    <text x="{info_x:.1f}" y="{y_cursor:.1f}" class="divider">──────────────────────────────</text>'
    )
    for k, v in INFO_LINES:
        y_cursor += info_line_h
        info_nodes.append(
            f'    <text x="{info_x:.1f}" y="{y_cursor:.1f}" class="mono" xml:space="preserve">'
            f'<tspan class="key">{html.escape(f"{k:<5}")}</tspan>'
            f'<tspan class="at"> · </tspan>'
            f'<tspan class="val">{html.escape(v, quote=False)}</tspan></text>'
        )

    y_cursor += int(info_line_h * 1.45)
    swatch_nodes = [
        f'    <circle cx="{info_x + 7 + i * 24:.1f}" cy="{y_cursor - 4:.1f}" r="6" fill="{color}" />'
        for i, color in enumerate(theme["swatches"])
    ]

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{svg_w}" height="{svg_h}" viewBox="0 0 {svg_w} {svg_h}" role="img" aria-label="{html.escape(TITLE_USER)} anime dot-matrix neofetch card">
  <defs>
    <linearGradient id="artGrad" gradientUnits="userSpaceOnUse" x1="{art_x:.1f}" y1="{art_start_y:.1f}" x2="{art_x + art_w:.1f}" y2="{art_start_y + art_h:.1f}">
      <stop offset="0%" stop-color="{g0}" />
      <stop offset="50%" stop-color="{g1}" />
      <stop offset="100%" stop-color="{g2}" />
    </linearGradient>
    <style>
      .mono {{ font-family: {FONT_STACK}; font-size: {info_font_size}px; }}
      .header {{ font-family: {FONT_STACK}; font-size: 11px; fill: {theme['header_text']}; }}
      .title {{ font-weight: 700; fill: {theme['title']}; }}
      .host {{ font-weight: 700; fill: {theme['host']}; }}
      .cursor {{ fill: {theme['host']}; }}
      .at {{ fill: {theme['at']}; }}
      .divider {{ font-family: {FONT_STACK}; font-size: 12px; fill: {theme['divider']}; }}
      .key {{ font-weight: 700; fill: {theme['key']}; }}
      .val {{ fill: {theme['val']}; }}
    </style>
  </defs>
{terminal_frame(svg_w, svg_h, "~/profile", theme)}
  <g fill="url(#artGrad)">
{chr(10).join(dot_nodes)}
  </g>
  <g>
{chr(10).join(info_nodes)}
{chr(10).join(swatch_nodes)}
  </g>
</svg>
"""


def render_divider_svg(theme: dict) -> str:
    """Build a subtle fading purple-to-blue horizontal divider with a center diamond."""
    g0, g1, g2 = theme["grad"]
    mid = CARD_WIDTH // 2
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{CARD_WIDTH}" height="14" viewBox="0 0 {CARD_WIDTH} 14" aria-hidden="true">
  <defs>
    <linearGradient id="divGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{g0}" stop-opacity="0" />
      <stop offset="22%" stop-color="{g0}" stop-opacity="0.7" />
      <stop offset="50%" stop-color="{g1}" stop-opacity="1" />
      <stop offset="78%" stop-color="{g2}" stop-opacity="0.7" />
      <stop offset="100%" stop-color="{g2}" stop-opacity="0" />
    </linearGradient>
  </defs>
  <rect x="0" y="6.25" width="{CARD_WIDTH}" height="1.5" fill="url(#divGrad)" />
  <polygon points="{mid},2 {mid + 5},7 {mid},12 {mid - 5},7" fill="{g1}" />
</svg>
"""


def render_stack_svg(lang_bytes: dict[str, int], theme: dict) -> str:
    """Build the language breakdown & tool pills card."""
    pad_x = 26
    usable_w = CARD_WIDTH - pad_x * 2

    if lang_bytes:
        items = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)
    else:
        items = list(FALLBACK_LANGS)

    total = sum(v for _, v in items) or 1
    top = items[:5]
    remainder = sum(v for _, v in items[5:])
    if remainder > 0:
        top.append(("Other", remainder))

    # Clipped horizontal segmented progress bar
    bar_x, bar_y, bar_h = pad_x, 62, 14
    segments = []
    legend_nodes = []
    cur_x = bar_x
    for i, (name, val) in enumerate(top):
        color = theme["lang_colors"][i % len(theme["lang_colors"])]
        pct = (val / total) * 100
        seg_w = (bar_x + usable_w - cur_x) if i == len(top) - 1 else max(4.0, (val / total) * usable_w)
        segments.append(f'    <rect x="{cur_x:.1f}" y="{bar_y}" width="{seg_w:.1f}" height="{bar_h}" fill="{color}" />')
        cur_x += seg_w

        col = i % 3
        row = i // 3
        lx = pad_x + col * (usable_w // 3)
        ly = 104 + row * 24
        short_name = name if len(name) <= 13 else name[:12] + "…"
        legend_nodes.append(
            f'    <circle cx="{lx + 5}" cy="{ly - 4}" r="4.5" fill="{color}" />\n'
            f'    <text x="{lx + 16}" y="{ly}" class="mono"><tspan class="val">{html.escape(short_name)}</tspan>'
            f'<tspan class="muted">  {pct:.1f}%</tspan></text>'
        )

    legend_rows = (len(top) + 2) // 3
    sep_y = 104 + legend_rows * 24 - 6

    # Auto-wrapping tool pills row
    pill_x = pad_x
    pill_y = sep_y + 18
    pill_h = 24
    pill_nodes = []
    for tag in TOOL_TAGS:
        pw = int(len(tag) * 6.8 + 22)
        if pill_x + pw > CARD_WIDTH - pad_x and pill_x > pad_x:
            pill_x = pad_x
            pill_y += pill_h + 10
        pill_nodes.append(
            f'    <rect x="{pill_x}" y="{pill_y}" width="{pw}" height="{pill_h}" rx="12" fill="{theme["pill_bg"]}" stroke="{theme["pill_border"]}" stroke-width="1" />\n'
            f'    <text x="{pill_x + pw / 2:.1f}" y="{pill_y + 16}" text-anchor="middle" class="pill">{html.escape(tag)}</text>'
        )
        pill_x += pw + 10

    svg_h = pill_y + pill_h + 22
    g0, g1, g2 = theme["grad"]

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{CARD_WIDTH}" height="{svg_h}" viewBox="0 0 {CARD_WIDTH} {svg_h}" role="img" aria-label="{html.escape(TITLE_USER)} languages and tech stack">
  <defs>
    <clipPath id="stackBarClip">
      <rect x="{bar_x}" y="{bar_y}" width="{usable_w}" height="{bar_h}" rx="7" />
    </clipPath>
    <linearGradient id="accentTop" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{g0}" />
      <stop offset="50%" stop-color="{g1}" />
      <stop offset="100%" stop-color="{g2}" />
    </linearGradient>
    <style>
      .header {{ font-family: {FONT_STACK}; font-size: 11px; fill: {theme['header_text']}; }}
      .label {{ font-family: {FONT_STACK}; font-size: 10.5px; font-weight: 700; letter-spacing: 0.08em; fill: url(#accentTop); }}
      .mono {{ font-family: {FONT_STACK}; font-size: 12px; }}
      .val {{ fill: {theme['val']}; font-weight: 600; }}
      .muted {{ fill: {theme['muted']}; }}
      .pill {{ font-family: {FONT_STACK}; font-size: 11px; fill: {theme['pill_text']}; }}
    </style>
  </defs>
{terminal_frame(CARD_WIDTH, svg_h, "~/stack", theme)}
  <text x="{pad_x}" y="52" class="label">LANGUAGES ACROSS PUBLIC REPOS</text>
  <rect x="{bar_x}" y="{bar_y}" width="{usable_w}" height="{bar_h}" rx="7" fill="{theme['surface']}" />
  <g clip-path="url(#stackBarClip)">
{chr(10).join(segments)}
  </g>
  <g>
{chr(10).join(legend_nodes)}
  </g>
  <line x1="{pad_x}" y1="{sep_y}" x2="{CARD_WIDTH - pad_x}" y2="{sep_y}" stroke="{theme['header_line']}" stroke-width="1" />
  <g>
{chr(10).join(pill_nodes)}
  </g>
</svg>
"""


def render_repo_card_svg(spec: dict, live_repo: dict | None, idx: int, theme: dict) -> str:
    """Build a single clickable 2x2 project card with a matching purple-to-blue accent bar."""
    w, h = 400, 160
    pad_x = 20
    g0, g1, g2 = theme["grad"]

    repo_name = spec["repo"]
    desc = (live_repo.get("description") if live_repo else None) or spec["desc"]
    lang = (live_repo.get("language") if live_repo else None) or spec["lang"]
    stars = int(live_repo.get("stargazers_count", 0)) if live_repo else 0
    tag = spec["tag"]

    wrapped = textwrap.wrap(desc.strip(), width=46)
    if len(wrapped) > 3:
        wrapped = wrapped[:3]
        line = wrapped[2][:43] if len(wrapped[2]) > 43 else wrapped[2]
        wrapped[2] = line.rstrip(".,;: ") + "..."

    desc_nodes = [
        f'  <text x="{pad_x}" y="{70 + i * 19}" class="desc">{html.escape(line, quote=False)}</text>'
        for i, line in enumerate(wrapped)
    ]

    dot_color = theme["lang_colors"][idx % len(theme["lang_colors"])]
    star_node = ""
    if stars > 0:
        star_x = pad_x + 14 + len(lang) * 7.2 + 16
        star_node = f'  <text x="{star_x:.1f}" y="138" class="muted">&#9733; {stars}</text>'

    pill_w = int(len(tag) * 6.5 + 18)
    pill_x = w - pad_x - pill_w

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{html.escape(repo_name)}">
  <defs>
    <clipPath id="cardClip{idx}">
      <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="12" />
    </clipPath>
    <linearGradient id="cardGrad{idx}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{g0}" />
      <stop offset="50%" stop-color="{g1}" />
      <stop offset="100%" stop-color="{g2}" />
    </linearGradient>
    <style>
      .name {{ font-family: {FONT_STACK}; font-size: 13.5px; font-weight: 700; fill: {theme['val']}; }}
      .prompt {{ font-family: {FONT_STACK}; font-size: 13.5px; font-weight: 700; fill: {theme['title']}; }}
      .desc {{ font-family: {FONT_STACK}; font-size: 11.5px; fill: {theme['muted']}; }}
      .lang {{ font-family: {FONT_STACK}; font-size: 11.5px; font-weight: 600; fill: {theme['val']}; }}
      .muted {{ font-family: {FONT_STACK}; font-size: 11.5px; fill: {theme['muted']}; }}
      .pill {{ font-family: {FONT_STACK}; font-size: 10.5px; fill: {theme['pill_text']}; }}
    </style>
  </defs>
  <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="12" fill="{theme['bg']}" stroke="{theme['border']}" stroke-width="1.5" />
  <rect x="0" y="0" width="{w}" height="4" fill="url(#cardGrad{idx})" clip-path="url(#cardClip{idx})" />
  <text x="{pad_x}" y="38"><tspan class="prompt">&gt; </tspan><tspan class="name">{html.escape(repo_name)}</tspan></text>
  <line x1="{pad_x}" y1="49" x2="{w - pad_x}" y2="49" stroke="{theme['header_line']}" stroke-width="1" />
{chr(10).join(desc_nodes)}
  <circle cx="{pad_x + 5}" cy="134" r="4.5" fill="{dot_color}" />
  <text x="{pad_x + 15}" y="138" class="lang">{html.escape(lang)}</text>
{star_node}
  <rect x="{pill_x}" y="122" width="{pill_w}" height="22" rx="11" fill="{theme['pill_bg']}" stroke="{theme['pill_border']}" stroke-width="1" />
  <text x="{pill_x + pill_w / 2:.1f}" y="136.5" text-anchor="middle" class="pill">{html.escape(tag)}</text>
</svg>
"""


def render_activity_svg(
    calendar: dict | None,
    profile: dict | None,
    repos: list[dict],
    theme: dict,
) -> str:
    """Build the activity card: 26-week purple-blue heatmap if token present, else live REST summary."""
    pad_x = 26
    g0, g1, g2 = theme["grad"]

    if calendar and calendar.get("weeks"):
        all_weeks = calendar["weeks"]
        weeks = all_weeks[-26:]
        year_total = calendar.get("totalContributions", 0)
        last26_total = sum(
            d.get("contributionCount", 0) for w in weeks for d in w.get("contributionDays", [])
        )
        cur_streak, best_streak = compute_streaks(all_weeks)

        cell = 18
        gap = 4
        grid_w = len(weeks) * cell + max(0, len(weeks) - 1) * gap
        day_label_w = 34
        start_x = (CARD_WIDTH - (grid_w + day_label_w)) // 2 + day_label_w
        grid_y = 132

        # Month labels above the first column of each month
        month_nodes = []
        last_month = None
        last_mx = -999
        for wi, week in enumerate(weeks):
            days = week.get("contributionDays", [])
            if not days:
                continue
            dt = datetime.fromisoformat(days[0]["date"])
            m_label = dt.strftime("%b")
            mx = start_x + wi * (cell + gap)
            if m_label != last_month and mx - last_mx >= 32:
                month_nodes.append(f'    <text x="{mx}" y="{grid_y - 10}" class="muted">{m_label}</text>')
                last_month = m_label
                last_mx = mx

        day_nodes = []
        for row_idx, label in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
            dy = grid_y + row_idx * (cell + gap) + 13
            day_nodes.append(f'    <text x="{start_x - 8}" y="{dy}" text-anchor="end" class="muted">{label}</text>')

        cell_nodes = []
        for wi, week in enumerate(weeks):
            for di, day in enumerate(week.get("contributionDays", [])):
                lvl = LEVEL_MAP.get(day.get("contributionLevel", "NONE"), 0)
                fill = theme["heat"][lvl]
                cx = start_x + wi * (cell + gap)
                cy = grid_y + di * (cell + gap)
                cell_nodes.append(
                    f'    <rect x="{cx}" y="{cy}" width="{cell}" height="{cell}" rx="3.5" fill="{fill}">'
                    f'<title>{html.escape(day["date"])}: {day.get("contributionCount", 0)} contributions</title></rect>'
                )

        # Compact legend aligned to bottom right of the heatmap
        legend_y = grid_y + 7 * cell + 6 * gap + 18
        leg_end_x = start_x + grid_w
        sq_start_x = leg_end_x - 36 - 5 * 14
        legend_nodes = [
            f'    <text x="{sq_start_x - 8}" y="{legend_y + 9}" text-anchor="end" class="muted">Less</text>'
        ]
        for i, col in enumerate(theme["heat"]):
            legend_nodes.append(
                f'    <rect x="{sq_start_x + i * 14}" y="{legend_y}" width="11" height="11" rx="2.5" fill="{col}" />'
            )
        legend_nodes.append(
            f'    <text x="{sq_start_x + 5 * 14 + 4}" y="{legend_y + 9}" class="muted">More</text>'
        )

        kpis = [
            ("PAST YEAR", f"{year_total:,}"),
            ("LAST 26 WEEKS", f"{last26_total:,}"),
            ("CURRENT STREAK", f"{cur_streak} d"),
            ("LONGEST STREAK", f"{best_streak} d"),
        ]
        kpi_nodes = []
        for i, (k_label, k_val) in enumerate(kpis):
            kx = pad_x + i * ((CARD_WIDTH - pad_x * 2) // 4)
            kpi_nodes.append(
                f'    <text x="{kx}" y="60" class="klabel">{k_label}</text>\n'
                f'    <text x="{kx}" y="84" class="kval">{html.escape(k_val)}</text>'
            )

        svg_h = legend_y + 30
        return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{CARD_WIDTH}" height="{svg_h}" viewBox="0 0 {CARD_WIDTH} {svg_h}" role="img" aria-label="{html.escape(TITLE_USER)} 26-week contribution activity">
  <defs>
    <!-- Continuous gradient shared across the entire KPI row -->
    <linearGradient id="actGrad" gradientUnits="userSpaceOnUse" x1="{pad_x}" y1="0" x2="{CARD_WIDTH - pad_x}" y2="0">
      <stop offset="0%" stop-color="{g0}" />
      <stop offset="50%" stop-color="{g1}" />
      <stop offset="100%" stop-color="{g2}" />
    </linearGradient>
    <style>
      .header {{ font-family: {FONT_STACK}; font-size: 11px; fill: {theme['header_text']}; }}
      .klabel {{ font-family: {FONT_STACK}; font-size: 10px; font-weight: 700; letter-spacing: 0.08em; fill: {theme['muted']}; }}
      .kval {{ font-family: {FONT_STACK}; font-size: 18px; font-weight: 700; fill: url(#actGrad); }}
      .muted {{ font-family: {FONT_STACK}; font-size: 10.5px; fill: {theme['muted']}; }}
    </style>
  </defs>
{terminal_frame(CARD_WIDTH, svg_h, "~/activity", theme)}
  <g>
{chr(10).join(kpi_nodes)}
  </g>
  <line x1="{pad_x}" y1="99" x2="{CARD_WIDTH - pad_x}" y2="99" stroke="{theme['header_line']}" stroke-width="1" />
  <g>
{chr(10).join(month_nodes)}
{chr(10).join(day_nodes)}
{chr(10).join(cell_nodes)}
{chr(10).join(legend_nodes)}
  </g>
</svg>
"""

    # Fallback mode (no GITHUB_TOKEN): live public REST API overview
    total_repos = profile.get("public_repos", len(repos)) if profile else len(repos)
    total_stars = sum(int(r.get("stargazers_count", 0)) for r in repos)
    followers = profile.get("followers", 0) if profile else 0
    recent = sorted(repos, key=lambda r: r.get("pushed_at", ""), reverse=True)[:4]
    last_push = recent[0]["pushed_at"][:10] if recent and recent[0].get("pushed_at") else "n/a"

    kpis = [
        ("PUBLIC REPOS", str(total_repos) if (profile or repos) else "—"),
        ("TOTAL STARS", str(total_stars) if repos else "—"),
        ("FOLLOWERS", str(followers) if profile else "—"),
        ("LAST PUSH", last_push if recent else "—"),
    ]
    kpi_nodes = []
    for i, (k_label, k_val) in enumerate(kpis):
        kx = pad_x + i * ((CARD_WIDTH - pad_x * 2) // 4)
        kpi_nodes.append(
            f'    <text x="{kx}" y="60" class="klabel">{k_label}</text>\n'
            f'    <text x="{kx}" y="84" class="kval">{html.escape(k_val)}</text>'
        )

    row_nodes = []
    y_row = 136
    if recent:
        for i, repo in enumerate(recent):
            dot_col = theme["lang_colors"][i % len(theme["lang_colors"])]
            rname = repo.get("name", "unknown")
            if len(rname) > 32:
                rname = rname[:31] + "…"
            rlang = repo.get("language") or "—"
            rdate = (repo.get("pushed_at") or "")[:10]
            row_nodes.append(
                f'    <circle cx="{pad_x + 5}" cy="{y_row - 4}" r="4" fill="{dot_col}" />\n'
                f'    <text x="{pad_x + 17}" y="{y_row}" class="rname">{html.escape(rname)}</text>\n'
                f'    <text x="360" y="{y_row}" class="muted">{html.escape(rlang)}</text>\n'
                f'    <text x="{CARD_WIDTH - pad_x}" y="{y_row}" text-anchor="end" class="muted">{html.escape(rdate)}</text>'
            )
            y_row += 24
    else:
        row_nodes.append(
            f'    <text x="{pad_x}" y="{y_row}" class="muted">Connect internet or run GitHub Actions to populate live activity.</text>'
        )
        y_row += 24

    note_y = y_row + 8
    svg_h = note_y + 20

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{CARD_WIDTH}" height="{svg_h}" viewBox="0 0 {CARD_WIDTH} {svg_h}" role="img" aria-label="{html.escape(TITLE_USER)} GitHub activity summary">
  <defs>
    <!-- Continuous gradient shared across the entire KPI row -->
    <linearGradient id="actGrad" gradientUnits="userSpaceOnUse" x1="{pad_x}" y1="0" x2="{CARD_WIDTH - pad_x}" y2="0">
      <stop offset="0%" stop-color="{g0}" />
      <stop offset="50%" stop-color="{g1}" />
      <stop offset="100%" stop-color="{g2}" />
    </linearGradient>
    <style>
      .header {{ font-family: {FONT_STACK}; font-size: 11px; fill: {theme['header_text']}; }}
      .klabel {{ font-family: {FONT_STACK}; font-size: 10px; font-weight: 700; letter-spacing: 0.08em; fill: {theme['muted']}; }}
      .kval {{ font-family: {FONT_STACK}; font-size: 18px; font-weight: 700; fill: url(#actGrad); }}
      .slabel {{ font-family: {FONT_STACK}; font-size: 10.5px; font-weight: 700; letter-spacing: 0.08em; fill: url(#actGrad); }}
      .rname {{ font-family: {FONT_STACK}; font-size: 12px; font-weight: 600; fill: {theme['val']}; }}
      .muted {{ font-family: {FONT_STACK}; font-size: 11px; fill: {theme['muted']}; }}
      .note {{ font-family: {FONT_STACK}; font-size: 10px; fill: {theme['muted']}; }}
    </style>
  </defs>
{terminal_frame(CARD_WIDTH, svg_h, "~/activity", theme)}
  <g>
{chr(10).join(kpi_nodes)}
  </g>
  <line x1="{pad_x}" y1="99" x2="{CARD_WIDTH - pad_x}" y2="99" stroke="{theme['header_line']}" stroke-width="1" />
  <text x="{pad_x}" y="116" class="slabel">RECENTLY UPDATED</text>
  <g>
{chr(10).join(row_nodes)}
  </g>
  <text x="{pad_x}" y="{note_y}" class="note">Tip: enable the GitHub Actions workflow to render the full 26-week heatmap.</text>
</svg>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate matching dark/light GitHub profile SVGs.")
    parser.add_argument("image", nargs="?", default="assets/anime.png", help="Source image for the dot-matrix hero.")
    parser.add_argument("--skip-hero", action="store_true", help="Keep existing hero-*.svg files untouched.")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    token = os.getenv("GITHUB_TOKEN") or None

    # 1. Hero card (rebuilt only when the source image exists and --skip-hero is not set)
    image_path = Path(args.image)
    if not args.skip_hero and image_path.exists():
        dots, cols, rows = image_to_dot_grid(image_path)
        for mode, theme in THEMES.items():
            out = OUT_DIR / f"hero-{mode}.svg"
            out.write_text(render_hero_dots_svg(dots, cols, rows, theme), encoding="utf-8")
            print(f"Generated: {out}")
    elif not args.skip_hero:
        print(f"Skipped hero (image not found at {image_path}; keeping existing hero SVGs).")

    # 2. Fetch live GitHub metadata (gracefully falls back offline or on rate limit)
    profile, repos, lang_bytes = fetch_github_data(token)
    repo_lookup = {r["name"].lower(): r for r in repos if "name" in r}
    calendar = fetch_contributions_graphql(token) if token else None

    # 3. Generate divider, stack card, 2x2 repo cards, and activity card
    for mode, theme in THEMES.items():
        divider_out = OUT_DIR / f"divider-{mode}.svg"
        divider_out.write_text(render_divider_svg(theme), encoding="utf-8")
        print(f"Generated: {divider_out}")

        stack_out = OUT_DIR / f"stack-{mode}.svg"
        stack_out.write_text(render_stack_svg(lang_bytes, theme), encoding="utf-8")
        print(f"Generated: {stack_out}")

        for idx, spec in enumerate(FEATURED_REPOS):
            live_repo = repo_lookup.get(spec["repo"].lower())
            card_out = OUT_DIR / f"card-{spec['slug']}-{mode}.svg"
            card_out.write_text(render_repo_card_svg(spec, live_repo, idx, theme), encoding="utf-8")
            print(f"Generated: {card_out}")

        act_out = OUT_DIR / f"activity-{mode}.svg"
        act_out.write_text(render_activity_svg(calendar, profile, repos, theme), encoding="utf-8")
        print(f"Generated: {act_out}")


if __name__ == "__main__":
    main()