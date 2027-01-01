#!/usr/bin/env python3
"""Generate every profile widget from live GitHub data in the SNRSUI design language.

No third-party chart services: data comes straight from the GitHub GraphQL API and is
rendered into the repo as plain SVG (text converted to outlines, fonts shipped in assets).
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import svglib as S  # noqa: E402

LOGIN = "iamthelaughingsun"
FEATURED = ["openriot", "SNRSUI", "rounded-corners", "format"]
ROOT = Path(__file__).resolve().parent.parent
W = 960
PAD = 30

MONTHS = {
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "ru": ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"],
}

LABELS = {
    "en": {
        "stats_title": ("GitHub", " stats."),
        "stats_sub": "last 12 months",
        "tiles": ["contributions", "active days", "current streak", "public repos", "stars", "followers"],
        "streak_title": ("Commit", " streaks."),
        "streak_sub": "day runs",
        "current": "current",
        "longest": "longest",
        "days": "days",
        "since": "since {}",
        "until": "ended {}",
        "week_activity": "weekly activity",
        "langs_title": ("Top", " languages."),
        "langs_sub": "by primary language of public repos",
        "other": "Other",
        "contrib_title": ("Contribution", " calendar."),
        "contrib_sub": "in the last year",
        "legend_less": "less",
        "legend_more": "more",
        "three_d_title": ("Contributions", " in 3D."),
        "three_d_sub": "one column = one day · peak {n} on {d}",
        "repos_title": ("Top", " repositories."),
        "repos_sub": "selected projects",
        "forks": "forks",
        "no_desc": "No description.",
        "stack_title": ("Tech", " stack."),
        "stack_sub": "tools I reach for",
        "quote_title": ("The", " idea."),
        "quote": "You can code anything. Coming up with the idea is the hard part.",
        "quote_by": "Aki · iamthelaughingsun",
        "updated": "updated {}",
    },
    "ru": {
        "stats_title": ("Цифры", " GitHub."),
        "stats_sub": "последние 12 месяцев",
        "tiles": ["контрибуций", "активных дней", "серия", "публичных репо", "звёзд", "подписчиков"],
        "streak_title": ("Серии", " коммитов."),
        "streak_sub": "дней подряд",
        "current": "сейчас",
        "longest": "рекорд",
        "days": "дн.",
        "since": "с {}",
        "until": "до {}",
        "week_activity": "активность по неделям",
        "langs_title": ("Топ", " языков."),
        "langs_sub": "по основному языку публичных репо",
        "other": "Другое",
        "contrib_title": ("Календарь", " вклада."),
        "contrib_sub": "за последний год",
        "legend_less": "меньше",
        "legend_more": "больше",
        "three_d_title": ("Вклад", " в 3D."),
        "three_d_sub": "один столбик — один день · пик {n} ({d})",
        "repos_title": ("Топ", " репозиториев."),
        "repos_sub": "избранные проекты",
        "forks": "форков",
        "no_desc": "Без описания.",
        "stack_title": ("Мой", " стек."),
        "stack_sub": "чем пользуюсь",
        "quote_title": ("Главное", " — идея."),
        "quote": "Запрограммировать можно что угодно. Придумать — не всегда.",
        "quote_by": "Аки · iamthelaughingsun",
        "updated": "обновлено {}",
    },
}

STACK = [
    ("web", ["Nuxt", "Vue", "React", "Next.js", "TypeScript", "Tailwind CSS", "GSAP", "Three.js"]),
    ("backend", ["Go", "Gin", "GORM", "Python", "FastAPI", "Django", "Rust", "Tokio", "Node.js"]),
    ("mobile", ["Flutter", "Dart", "Kotlin", "Swift"]),
    ("data", ["PostgreSQL", "Redis", "MongoDB", "ClickHouse"]),
    ("infra", ["Linux", "Docker", "Caddy", "Traefik", "GitHub Actions", "Coolify"]),
    ("ai", ["LLM agents", "MCP", "RAG", "embeddings", "vector DBs", "Ollama"]),
    ("tools", ["Git", "Postman", "Figma", "Obsidian"]),
]
STACK_GROUPS = {
    "en": {"web": "Web", "backend": "Backend", "mobile": "Mobile", "data": "Data", "infra": "Infra", "ai": "AI", "tools": "Tools"},
    "ru": {"web": "Веб", "backend": "Бэкенд", "mobile": "Мобайл", "data": "Данные", "infra": "Инфра", "ai": "AI", "tools": "Инструменты"},
}

QUERY = """query($login: String!) {
  user(login: $login) {
    name
    followers { totalCount }
    repositories(privacy: PUBLIC, ownerAffiliations: OWNER, first: 100, orderBy: {field: STARGAZERS, direction: DESC}) {
      totalCount
      nodes { name description stargazerCount forkCount isFork pushedAt primaryLanguage { name } }
    }
    contributionsCollection {
      totalCommitContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}"""


def token() -> str:
    for key in ("GH_TOKEN", "GITHUB_TOKEN"):
        if os.environ.get(key):
            return os.environ[key]
    return subprocess.check_output(["gh", "auth", "token"], text=True).strip()


def fetch(login: str) -> dict:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token()}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    if "errors" in payload:
        raise SystemExit(payload["errors"])
    return payload["data"]["user"]


# ---------------------------------------------------------------- data shaping


def calendar(user: dict) -> dict:
    weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    active = [d for d in days if d["contributionCount"] > 0]

    longest, cur, longest_end = 0, 0, None
    for d in days:
        if d["contributionCount"] > 0:
            cur += 1
            if cur > longest:
                longest, longest_end = cur, d["date"]
        else:
            cur = 0
    tail = list(reversed(days))
    if tail and tail[0]["contributionCount"] == 0:
        tail = tail[1:]  # today is still in progress, don't break the streak on it
    current = 0
    for d in tail:
        if d["contributionCount"] > 0:
            current += 1
        else:
            break
    peak = max(days, key=lambda d: d["contributionCount"])
    return {
        "weeks": weeks,
        "days": days,
        "peak": peak,
        "total": user["contributionsCollection"]["contributionCalendar"]["totalContributions"],
        "active": len(active),
        "current": current,
        "longest": longest,
        "longest_end": longest_end,
        "current_start": tail[current - 1]["date"] if current else None,
        "weekly": [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks],
    }


def languages(repos: list[dict]) -> list[tuple[str, int]]:
    counts: dict[str, int] = {}
    for r in repos:
        lang = (r.get("primaryLanguage") or {}).get("name")
        if lang:
            counts[lang] = counts.get(lang, 0) + 1
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))


def top_repos(repos: list[dict], login: str, n: int = 4) -> list[dict]:
    by_name = {r["name"]: r for r in repos}
    picked = [by_name[nm] for nm in FEATURED if nm in by_name]
    if len(picked) < n:
        pool = [r for r in repos if not r["isFork"] and r["name"] != login and r not in picked]
        picked += sorted(pool, key=lambda r: (-r["stargazerCount"], r["pushedAt"]))[: n - len(picked)]
    return picked[:n]


def num(n: int, lang: str) -> str:
    s = f"{n:,}"
    return s.replace(",", "\u00a0") if lang == "ru" else s


def short_date(iso: str, lang: str) -> str:
    d = date.fromisoformat(iso)
    if lang == "ru":
        return f"{d.day:02d}.{d.month:02d}"
    return f"{d.day:02d} {MONTHS['en'][d.month - 1]}"


def full_date(d: date, lang: str) -> str:
    if lang == "ru":
        return f"{d.day:02d}.{d.month:02d}.{d.year}"
    return f"{d.day:02d} {MONTHS['en'][d.month - 1]} {d.year}"


def level(count: int) -> int:
    if count <= 0:
        return 0
    return min(4, 1 + int(math.log2(count)))


# ---------------------------------------------------------------- widgets

HEAT = ["#201e1c", "#5c221c", "#a03026", "#e04a3b", S.INK]


def widget_stats(user: dict, cal: dict, L: dict, lang: str) -> str:
    h = 190
    body = [S.card(W, h), S.grid_pattern(W, h)]
    title, accent = L["stats_title"]
    sub = L["updated"].format(full_date(date.today(), lang))
    body += S.card_title(W, title, accent, sub=sub)

    tiles = [
        (num(cal["total"], lang), L["tiles"][0], True),
        (num(cal["active"], lang), L["tiles"][1], False),
        (str(cal["current"]), L["tiles"][2], False),
        (num(user["repositories"]["totalCount"], lang), L["tiles"][3], False),
        (num(sum(r["stargazerCount"] for r in user["repositories"]["nodes"]), lang), L["tiles"][4], False),
        (num(user["followers"]["totalCount"], lang), L["tiles"][5], False),
    ]
    inner = W - 2 * PAD
    tw = inner / len(tiles)
    for i, (value, label, hot) in enumerate(tiles):
        cx = PAD + tw * (i + 0.5)
        t, _ = S.text(value, cx, 112, 34, fam=S.TITLE, weight=800, fill=S.INK if hot else S.TEXT, anchor="middle")
        body.append(t)
        lab, _ = S.text(label.upper(), cx, 140, 10.5, weight=600, fill=S.MUTED, anchor="middle", spacing=1.3)
        body.append(lab)
        if i:
            x = PAD + tw * i
            body.append(f'<path d="M {x:.1f} 86 L {x:.1f} 146" stroke="{S.BORDER}" stroke-width="1"/>')
    return S.svg(W, h, body, "GitHub stats")


def widget_streak(cal: dict, L: dict, lang: str) -> str:
    h = 152
    body = [S.card(W, h), S.grid_pattern(W, h)]
    title, accent = L["streak_title"]
    body += S.card_title(W, title, accent, sub=L["streak_sub"])

    def block(x: float, value: int, label: str, detail: str, hot: bool) -> None:
        t, _ = S.text(str(value), x, 106, 46, fam=S.TITLE, weight=800, fill=S.INK if hot else S.TEXT)
        body.append(t)
        vw = S.measure(str(value), 46, fam=S.TITLE, weight=800)
        d, _ = S.text(L["days"], x + vw + 6, 104, 15, weight=500, fill=S.MUTED)
        body.append(d)
        l, _ = S.text(label.upper(), x, 74, 10.5, weight=600, fill=S.MUTED, spacing=1.3)
        body.append(l)
        det, _ = S.text(detail, x, 128, 11.5, weight=400, fill=S.MUTED)
        body.append(det)

    cur_detail = L["since"].format(short_date(cal["current_start"], lang)) if cal["current_start"] else "—"
    long_detail = L["until"].format(short_date(cal["longest_end"], lang)) if cal["longest_end"] else "—"
    block(PAD, cal["current"], L["current"], cur_detail, hot=True)
    block(PAD + 190, cal["longest"], L["longest"], long_detail, hot=False)

    weekly = cal["weekly"]
    x0, x1, base, top = 470, W - PAD, 112, 76
    peak = max(weekly) or 1
    step = (x1 - x0) / len(weekly)
    body.append(f'<path d="M {x0} {base} L {x1} {base}" stroke="{S.BORDER}" stroke-width="1"/>')
    for i, v in enumerate(weekly):
        if v <= 0:
            continue
        bh = max((base - top) * v / peak, 2.0)
        y = base - bh
        body.append(
            f'<rect x="{x0 + i * step:.1f}" y="{y:.1f}" width="{max(step - 2.5, 2.5):.1f}" '
            f'height="{bh:.1f}" rx="1.5" fill="{S.INK if v >= peak * 0.7 else S.FILL}" '
            f'fill-opacity="{0.5 + 0.5 * v / peak:.2f}"/>'
        )
    lab, _ = S.text(L["week_activity"].upper(), x0, 74, 10.5, weight=600, fill=S.MUTED, spacing=1.3)
    body.append(lab)
    return S.svg(W, h, body, "Commit streaks")


def widget_langs(langs: list[tuple[str, int]], L: dict, lang: str) -> str:
    rows = langs[:6]
    if len(langs) > len(rows):
        rest = sum(c for _, c in langs[len(rows):])
        rows = rows + [(L["other"], rest)]
    total = sum(c for _, c in langs) or 1
    row_h = 46
    h = 92 + row_h * len(rows) + 6
    body = [S.card(W, h), S.grid_pattern(W, h)]
    title, accent = L["langs_title"]
    body += S.card_title(W, title, accent, sub=L["langs_sub"])
    inner = W - 2 * PAD
    for i, (name, count) in enumerate(rows):
        pct = count / total
        y = 96 + i * row_h
        t, _ = S.text(name, PAD, y, 15, fam=S.TITLE, weight=700, fill=S.TEXT)
        body.append(t)
        p, _ = S.text(f"{pct * 100:.0f}%", W - PAD, y, 14, fam=S.TITLE, weight=700, fill=S.INK, anchor="end")
        body.append(p)
        body.append(f'<rect x="{PAD}" y="{y + 9}" width="{inner}" height="9" rx="4.5" fill="{S.INSET}"/>')
        bw = max(inner * pct, 6)
        body.append(
            f'<defs><linearGradient id="lg{i}" x1="0" y1="0" x2="1" y2="0">'
            f'<stop offset="0" stop-color="{S.FILL}"/><stop offset="1" stop-color="{S.INK}"/></linearGradient></defs>'
            f'<rect x="{PAD}" y="{y + 9}" width="{bw:.1f}" height="9" rx="4.5" fill="url(#lg{i})"/>'
        )
    return S.svg(W, h, body, "Languages")


def widget_heatmap(cal: dict, L: dict, lang: str) -> str:
    weeks = cal["weeks"]
    cell, gap = 14, 3
    pitch = cell + gap
    grid_w = len(weeks) * pitch - gap
    x0 = (W - grid_w) / 2
    top = 92
    h = top + 7 * pitch - gap + 58
    body = [S.card(W, h), S.grid_pattern(W, h)]
    title, accent = L["contrib_title"]
    body += S.card_title(W, title, accent, sub=f"{num(cal['total'], lang)} · {L['contrib_sub']}")

    last_drawn = -10
    last_month = -1
    for wi, week in enumerate(weeks):
        d0 = date.fromisoformat(week["contributionDays"][0]["date"])
        if d0.month != last_month and (wi == 0 or d0.day <= 7) and wi - last_drawn >= 3 and wi < len(weeks) - 1:
            t, _ = S.text(MONTHS[lang][d0.month - 1], x0 + wi * pitch, top - 10, 11, weight=500, fill=S.MUTED)
            body.append(t)
            last_drawn = wi
            last_month = d0.month
        elif d0.month != last_month and wi - last_drawn >= 3:
            last_month = d0.month
        for day in week["contributionDays"]:
            row = date.fromisoformat(day["date"]).isoweekday() % 7
            body.append(
                f'<rect x="{x0 + wi * pitch:.1f}" y="{top + row * pitch:.1f}" '
                f'width="{cell}" height="{cell}" rx="3.5" fill="{HEAT[level(day["contributionCount"])]}"/>'
            )

    # legend, right aligned inside the card
    sq, sp = 11, 4
    more_w = S.measure(L["legend_more"], 11, weight=500)
    less_w = S.measure(L["legend_less"], 11, weight=500)
    group_w = less_w + 10 + 5 * sq + 4 * sp + 10 + more_w
    lx = W - PAD - group_w
    ly = h - 31
    t, _ = S.text(L["legend_less"], lx, ly + 10, 11, weight=500, fill=S.MUTED)
    body.append(t)
    sx = lx + less_w + 10
    for i in range(5):
        body.append(f'<rect x="{sx + i * (sq + sp)}" y="{ly}" width="{sq}" height="{sq}" rx="3" fill="{HEAT[i]}"/>')
    t2, _ = S.text(L["legend_more"], sx + 5 * (sq + sp) - sp + 10, ly + 10, 11, weight=500, fill=S.MUTED)
    body.append(t2)
    return S.svg(W, h, body, "Contributions")


def _cube(x: float, y: float, z: float, lv: int, u: float, v: float) -> str:
    top_c = HEAT[lv]
    left_c = S.mix(top_c, "#000000", 0.34)
    right_c = S.mix(top_c, "#000000", 0.56)
    if lv == 0:
        left_c, right_c = "#141312", "#100f0e"

    def pts(*p):
        return " ".join(f"{px:.1f},{py:.1f}" for px, py in p)

    edge = 'stroke="#0c0b0a" stroke-width="0.7" stroke-linejoin="round"'
    sides = ""
    if z > 0.5:
        sides = (
            f'<polygon points="{pts((x - u, y - z), (x, y - z + v), (x, y + v), (x - u, y))}" fill="{left_c}" {edge}/>'
            f'<polygon points="{pts((x, y - z + v), (x + u, y - z), (x + u, y), (x, y + v))}" fill="{right_c}" {edge}/>'
        )
    top = f'<polygon points="{pts((x, y - z - v), (x + u, y - z), (x, y - z + v), (x - u, y - z))}" fill="{top_c}" {edge}/>'
    return sides + top


def widget_3d(cal: dict, L: dict, lang: str) -> str:
    weeks = cal["weeks"]
    u, v = 12.4, 5.9
    cols = []
    for wi, week in enumerate(weeks):
        for day in week["contributionDays"]:
            d = date.fromisoformat(day["date"]).isoweekday() % 7
            c = day["contributionCount"]
            z = 0.0 if c <= 0 else min(92.0, 7 + 11.5 * math.log2(c + 1))
            cols.append((wi, d, z, level(c)))
    cols.sort(key=lambda t: (t[0] + t[1], t[0]))
    xs = [(cl[0] - cl[1]) * u for cl in cols]
    ys = [(cl[0] + cl[1]) * v - cl[2] for cl in cols]
    minx, maxx = min(xs) - u, max(xs) + u
    miny, maxy = min(ys) - 2 * v, max(ys) + 2 * v
    head = 84
    ox = (W - (maxx - minx)) / 2 - minx
    oy = head + 10 - miny
    h = math.ceil(oy + maxy + 58)

    body = [S.card(W, h), S.grid_pattern(W, h)]
    su, sv = u * 0.84, v * 0.82
    peak_geo = None
    for wi, d, z, lv in cols:
        x = ox + (wi - d) * u
        y = oy + (wi + d) * v
        body.append(_cube(x, y, z, lv, su, sv))
        day_str = weeks[wi]["contributionDays"][d]["date"]
        if day_str == cal["peak"]["date"]:
            peak_geo = (x, y - z)

    if peak_geo:
        px, py = peak_geo
        body.append(f'<path d="M {px:.1f} {py - sv - 8:.1f} L {px:.1f} {py - sv - 22:.1f}" stroke="{S.INK}" stroke-width="1.5"/>')
        body.append(f'<circle cx="{px:.1f}" cy="{py - sv - 27:.1f}" r="3.5" fill="{S.INK}"/>')

    # month labels following the front edge (d = 6)
    last_month, last_wi = -1, -9
    for wi, week in enumerate(weeks):
        d0 = date.fromisoformat(week["contributionDays"][0]["date"])
        if d0.month != last_month and wi >= 1 and d0.day <= 7 and wi - last_wi >= 3 and wi < len(weeks) - 1:
            mx = ox + (wi - 6) * u
            my = oy + (wi + 6) * v + 18
            t, _ = S.text(MONTHS[lang][d0.month - 1], mx, my, 11, weight=500, fill=S.MUTED, anchor="middle")
            body.append(t)
            last_month, last_wi = d0.month, wi
        elif d0.month != last_month and wi - last_wi >= 3:
            last_month = d0.month

    title, accent = L["three_d_title"]
    peak = cal["peak"]
    sub = L["three_d_sub"].format(n=peak["contributionCount"], d=short_date(peak["date"], lang))
    body += S.card_title(W, title, accent, sub=sub)

    # legend, bottom-left so it stays clear of the cluster
    sq, sp = 11, 4
    lx, ly = PAD, h - 31
    t, lw = S.text(L["legend_less"], lx, ly + 10, 11, weight=500, fill=S.MUTED)
    body.append(t)
    sx = lx + lw + 10
    for i in range(5):
        body.append(f'<rect x="{sx + i * (sq + sp)}" y="{ly}" width="{sq}" height="{sq}" rx="3" fill="{HEAT[i]}"/>')
    t2, _ = S.text(L["legend_more"], sx + 5 * (sq + sp) - sp + 10, ly + 10, 11, weight=500, fill=S.MUTED)
    body.append(t2)
    return S.svg(W, h, body, "Contributions in 3D")


def wrap(s: str, max_w: float, size: float, *, weight: int = 400, fam: str = S.BODY) -> list[str]:
    words, lines, cur = s.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if S.measure(trial, size, fam=fam, weight=weight) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def ellipsize(line: str, max_w: float, size: float) -> str:
    while line and S.measure(line + "…", size) > max_w:
        line = line.rsplit(" ", 1)[0] if " " in line else line[:-1]
    return line + "…"


def widget_repos(repos: list[dict], L: dict) -> str:
    cw, ch, gap = (W - 2 * PAD - 24) / 2, 150, 24
    rows = (len(repos) + 1) // 2
    h = 74 + rows * ch + (rows - 1) * gap + 22
    body = [S.card(W, h), S.grid_pattern(W, h)]
    title, accent = L["repos_title"]
    body += S.card_title(W, title, accent, sub=L["repos_sub"])
    for i, r in enumerate(repos):
        cx = PAD + (i % 2) * (cw + gap)
        cy = 72 + (i // 2) * (ch + gap)
        body.append(
            f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cw:.1f}" height="{ch}" rx="14" fill="{S.PANEL}" stroke="{S.BORDER}"/>'
        )
        name, _ = S.text(r["name"], cx + 20, cy + 38, 20, fam=S.TITLE, weight=800, fill=S.TEXT)
        body.append(name)
        arrow, _ = S.text("↗", cx + cw - 20, cy + 36, 15, weight=500, fill=S.MUTED, anchor="end")
        body.append(arrow)
        desc = " ".join((r.get("description") or L["no_desc"]).split())
        all_lines = wrap(desc, cw - 40, 12.5)
        lines = all_lines[:2]
        if len(all_lines) > 2:
            lines[1] = ellipsize(lines[1], cw - 40, 12.5)
        for li, line in enumerate(lines):
            t, _ = S.text(line, cx + 20, cy + 62 + li * 17, 12.5, weight=400, fill=S.MUTED)
            body.append(t)
        lang_name = (r.get("primaryLanguage") or {}).get("name")
        my = cy + ch - 18
        if lang_name:
            body.append(f'<circle cx="{cx + 25}" cy="{my - 4}" r="4.5" fill="{S.FILL}"/>')
            lt, _ = S.text(lang_name, cx + 36, my, 12, weight=500, fill=S.MUTED)
        else:
            lt, _ = S.text("—", cx + 20, my, 12, weight=500, fill=S.MUTED)
        body.append(lt)
        stars = f"★ {r['stargazerCount']}  ·  {r['forkCount']} {L['forks']}"
        st, _ = S.text(stars, cx + cw - 20, my, 12, weight=500, fill=S.MUTED, anchor="end")
        body.append(st)
    return S.svg(W, h, body, "Top repositories")


def widget_stack(lang: str, L: dict) -> str:
    groups = STACK_GROUPS[lang]
    pill_h, pill_gap, pill_pad = 28, 8, 12
    label_x, pills_x = PAD, PAD + 128
    max_x = W - PAD
    laid: list[tuple[str, list[tuple[str, float, float]]]] = []
    y = 84
    for key, items in STACK:
        x = pills_x
        placed = []
        for it in items:
            tw = S.measure(it, 12, weight=500)
            pw = tw + 2 * pill_pad
            if x + pw > max_x and placed:
                x = pills_x
                y += pill_h + pill_gap
            placed.append((it, x, y))
            x += pw + pill_gap
        laid.append((groups[key], placed))
        y += pill_h + 14
    h = y + 18
    body = [S.card(W, h), S.grid_pattern(W, h)]
    title, accent = L["stack_title"]
    body += S.card_title(W, title, accent, sub=L["stack_sub"])
    for label, placed in laid:
        ly = placed[0][2] + 18
        gl, _ = S.text(label.upper(), label_x, ly, 10.5, weight=600, fill=S.MUTED, spacing=1.2)
        body.append(gl)
        for it, x, py in placed:
            tw = S.measure(it, 12, weight=500)
            pw = tw + 2 * pill_pad
            body.append(
                f'<rect x="{x:.1f}" y="{py:.1f}" width="{pw:.1f}" height="{pill_h}" rx="14" fill="{S.INSET}" stroke="{S.BORDER}"/>'
            )
            t, _ = S.text(it, x + pill_pad, py + 18.5, 12, weight=500, fill=S.TEXT)
            body.append(t)
    return S.svg(W, h, body, "Tech stack")


def widget_quote(L: dict) -> str:
    h = 108
    body = [S.card(W, h), S.grid_pattern(W, h)]
    body.append(f'<rect x="{PAD}" y="30" width="4" height="{h - 60}" rx="2" fill="{S.INK}"/>')
    title, accent = L["quote_title"]
    body.append(f'<circle cx="{PAD + 22}" cy="37" r="4" fill="{S.INK}"/>')
    t1, tw = S.text(title, PAD + 34, 42, 14, fam=S.TITLE, weight=800, fill=S.TEXT)
    t2, _ = S.text(accent, PAD + 34 + tw, 42, 14, fam=S.TITLE, weight=800, fill=S.INK, skew=9)
    body += [t1, t2]
    size = 19
    while S.measure(L["quote"], size, fam=S.TITLE, weight=700) > W - 2 * PAD - 22 and size > 12:
        size -= 1
    q, _ = S.text(L["quote"], PAD + 22, 72, size, fam=S.TITLE, weight=700, fill=S.TEXT)
    body.append(q)
    by, _ = S.text(L["quote_by"], PAD + 22, 92, 11.5, weight=500, fill=S.MUTED)
    body.append(by)
    return S.svg(W, h, body, "Quote")


def main() -> None:
    user = fetch(LOGIN)
    cal = calendar(user)
    repos = user["repositories"]["nodes"]
    langs = languages(repos)
    tops = top_repos(repos, LOGIN)
    print(f"contributions={cal['total']} active={cal['active']} streak={cal['current']}/{cal['longest']} repos={len(repos)} langs={langs[:7]}")

    outputs: dict[str, str] = {}
    for lang in ("en", "ru"):
        L = LABELS[lang]
        suffix = "" if lang == "en" else ".ru"
        outputs[f"stats{suffix}.svg"] = widget_stats(user, cal, L, lang)
        outputs[f"streak{suffix}.svg"] = widget_streak(cal, L, lang)
        outputs[f"langs{suffix}.svg"] = widget_langs(langs, L, lang)
        outputs[f"contributions{suffix}.svg"] = widget_heatmap(cal, L, lang)
        outputs[f"contributions-3d{suffix}.svg"] = widget_3d(cal, L, lang)
        outputs[f"repos{suffix}.svg"] = widget_repos(tops, L)
        outputs[f"stack{suffix}.svg"] = widget_stack(lang, L)
        outputs[f"quote{suffix}.svg"] = widget_quote(L)
    for name, content in outputs.items():
        (ROOT / name).write_text(content)
        print("wrote", name, len(content) // 1024, "KiB")


if __name__ == "__main__":
    main()
