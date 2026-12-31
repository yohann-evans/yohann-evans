"""Draw the whole profile as one transparent, animated SVG.

GitHub strips CSS from READMEs, so nothing can be layered over Markdown. Drawing
the page as a single image is what lets the shooting stars cross all of it.
"""

from __future__ import annotations

import math
import random
import textwrap
from dataclasses import dataclass
from datetime import date, timedelta
from xml.sax.saxutils import escape

from github_data import ProfileData, Streak

SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"

# l1..l4 are GitHub's own contribution graph colours for each theme.
DARK = {
    "text": "#e6edf3", "soft": "#a3b1c2", "mute": "#8292a6", "line": "#263241",
    "panel": "#0a101c", "accent": "#56d364", "dust": "#8ea3bd",
    "l1": "#033a16", "l2": "#196c2e", "l3": "#2ea043", "l4": "#56d364",
}
LIGHT = {
    "text": "#1f2328", "soft": "#4a5665", "mute": "#5b6878", "line": "#d1d9e0",
    "panel": "#f6f8fa", "accent": "#116329", "dust": "#9aa8b8",
    "l1": "#aceebb", "l2": "#4ac26b", "l3": "#2da44e", "l4": "#116329",
}


@dataclass(frozen=True)
class Layout:
    name: str
    width: int
    name_size: int
    body: int
    small: int
    term_font: float
    term_width: int
    gap: int  # vertical space between sections
    star_count: int

    @property
    def narrow(self) -> bool:
        return self.width < 500


WIDE = Layout("wide", 840, 38, 16, 13, 14, 500, 64, 15)
NARROW = Layout("narrow", 360, 31, 15, 12.5, 13, 360, 52, 12)
LAYOUTS = (WIDE, NARROW)


def n(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def text(x, y, content, cls, size, extra="") -> str:
    return (
        f'<text x="{n(x)}" y="{n(y)}" class="{cls}" font-size="{n(size)}"{extra}>'
        f"{escape(content)}</text>"
    )


def wrap(content: str, size: float, width: float) -> list[str]:
    limit = int(width / (size * 0.53))
    lines, line = [], ""
    for word in content.split():
        if line and len(line) + 1 + len(word) > limit:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return lines + [line] if line else lines


# --- Styles ------------------------------------------------------------------


def stylesheet(extra: str) -> str:
    def theme(colors: dict) -> str:
        fills = "".join(f".{k}{{fill:{colors[k]}}}" for k in ("text", "soft", "mute", "accent", "dust", "panel"))
        stops = "".join(f".{k}{{stop-color:{colors[k]}}}" for k in ("l1", "l2", "l3", "l4"))
        return f"{fills}{stops}.line{{stroke:{colors['line']}}}"

    return (
        f"<style>text{{font-family:{SANS}}}.mono{{font-family:{MONO}}}"
        ".b{font-weight:600}.line{fill:none}"
        f"{theme(DARK)}@media(prefers-color-scheme:light){{{theme(LIGHT)}}}"
        f"{extra}"
        "@media(prefers-reduced-motion:reduce){*{animation:none!important}}</style>"
    )


# --- Background --------------------------------------------------------------


def shooting_stars(layout: Layout, height: float) -> tuple[str, str, str]:
    """Return (defs, css, markup). Seeded, so daily rebuilds never move the stars."""
    rng = random.Random(20)
    width, count = layout.width, layout.star_count
    # Each step down the list fades out through one more contribution shade.
    ramps = (("l4", "l3", "l2", "l1"), ("l3", "l2", "l1"), ("l4", "l3", "l2"), ("l2", "l1"))
    defs = []
    for i, ramp in enumerate(ramps):
        stops = "".join(
            f'<stop offset="{n(k / len(ramp))}" class="{shade}" stop-opacity="{n(1 - k / len(ramp))}"/>'
            for k, shade in enumerate(ramp)
        )
        defs.append(
            f'<linearGradient id="t{i}">{stops}<stop offset="1" class="{ramp[-1]}" stop-opacity="0"/></linearGradient>'
            f'<radialGradient id="g{i}"><stop class="{ramp[0]}" stop-opacity=".55"/>'
            f'<stop offset=".4" class="{ramp[0]}" stop-opacity=".16"/>'
            f'<stop offset="1" class="{ramp[0]}" stop-opacity="0"/></radialGradient>'
        )

    css, markup = [".s{opacity:0}"], []
    slots = list(range(count))
    rng.shuffle(slots)
    for i in range(count):
        # Entry points are spread along the top and right edges of the full page.
        lane = (slots[i] + rng.random()) / count
        y = lane * height * 0.95 - height * 0.12
        x = width * rng.uniform(0.72, 1.08)
        angle = rng.uniform(118, 146)  # degrees, clockwise from +x: down and left
        travel = min(rng.uniform(0.9, 1.5) * width / abs(math.cos(math.radians(angle))), height * 0.95)
        length = rng.uniform(70, 210) * (0.7 if layout.narrow else 1)
        flight = travel / rng.uniform(300, 620)
        period = rng.uniform(17, 43)
        delay = 0.6 + i * 1.7 + rng.uniform(0, 1.6)
        end = 100 * flight / period
        ramp = i % len(ramps)
        size = (1.7, 1.4, 1.5, 1.2)[ramp]
        css.append(
            f"@keyframes s{i}{{0%{{transform:translateX(0);opacity:0}}"
            f"{n(end * 0.15)}%{{opacity:1}}{n(end * 0.62)}%{{opacity:.85}}"
            f"{n(end)}%,100%{{transform:translateX({n(travel)}px);opacity:0}}}}"
            f".s{i}{{animation:s{i} {n(period)}s linear {n(delay)}s infinite}}"
        )
        # Drawn pointing along +x with the head at the origin, then rotated.
        markup.append(
            f'<g transform="translate({n(x)} {n(y)}) rotate({n(angle)})"><g class="s s{i}">'
            f'<g transform="scale(-1 1)"><path d="M0 {n(-size * 0.7)}L{n(length)} 0L0 {n(size * 0.7)}z" fill="url(#t{ramp})"/></g>'
            f'<circle r="{n(size * 6)}" fill="url(#g{ramp})"/>'
            f'<circle r="{n(size)}" class="h{ramp}"/></g></g>'
        )
    css.append(f".h0,.h2{{fill:{DARK['l4']}}}.h1{{fill:{DARK['l3']}}}.h3{{fill:{DARK['l2']}}}")
    css.append(
        f"@media(prefers-color-scheme:light){{.h0,.h2{{fill:{LIGHT['l4']}}}"
        f".h1{{fill:{LIGHT['l3']}}}.h3{{fill:{LIGHT['l2']}}}}}"
    )
    return "".join(defs), "".join(css), "".join(markup)


def night_sky(layout: Layout, height: float) -> str:
    """Faint fixed stars and the arcs they trace around the celestial pole."""
    rng = random.Random(7)
    dust = "".join(
        f'<circle cx="{n(rng.uniform(0, layout.width))}" cy="{n(rng.uniform(0, height))}" '
        f'r="{n(rng.uniform(0.4, 0.95))}" opacity="{n(rng.uniform(0.15, 0.45))}"/>'
        for _ in range(int(layout.width * height / 14000))
    )
    pole_x, pole_y = layout.width - 40, -30
    scale = 0.6 if layout.narrow else 1
    arcs = "".join(
        f'<circle cx="{pole_x}" cy="{pole_y}" r="{n(r * scale)}" '
        f'stroke-dasharray="{dash}" opacity="{opacity}"/>'
        for r, dash, opacity in (
            (90, "none", 0.75), (150, "2 7", 0.9), (215, "none", 0.5), (290, "1 11", 0.8),
        )
    )
    return f'<g class="dust">{dust}</g><g class="line">{arcs}</g>'


# --- Sections: each returns (markup, y below the section) ---------------------


def section_title(layout: Layout, y: float, label: str) -> str:
    length = len(label) * 9  # fixed, so the rule starts right after it in any font
    return text(0, y, label, "mute b", 12, f' textLength="{length}"') + (
        f'<path class="line" d="M{length + 16} {n(y - 4)}H{layout.width}"/>'
    )


def header(layout: Layout, y: float, config: dict) -> tuple[str, float, str, float]:
    """Name, then introduction, typed like terminal output. Also returns the end time."""
    rng = random.Random(11)
    name = config["name"]
    names = [name["first"], name["last"]] if layout.narrow else [f"{name['first']} {name['last']}"]
    limit = int(layout.width / (layout.body * 0.602))
    intro = textwrap.wrap(config["introduction"], limit)
    # (line, class, font size, line height, seconds per character)
    lines = [(line, "text b", layout.name_size, 1.2, 0.055) for line in names]
    lines += [(line, "soft", layout.body, 1.6, 0.024) for line in intro]

    out, css, clock = [], [".hc{opacity:0}"], 0.4
    for index, (line, cls, size, leading, pace) in enumerate(lines):
        if index == len(names):
            y += 8
            clock += 0.35
        y += size * leading
        advance, start, steps = size * 0.602, clock, [(0.0, 0)]
        for column, char in enumerate(line):
            clock += pace * rng.uniform(0.6, 1.4)
            steps.append((clock - start, column + 1))
            if char != " ":
                out.append(text(column * advance, y, char, f"{cls} mono k", size, f' style="animation-delay:{n(clock)}s"'))
        clock += 0.12
        length = clock - start
        frames = "".join(
            f"{n(100 * t / length)}%{{opacity:1;transform:translateX({n(c * advance)}px)}}" for t, c in steps
        )
        # Each line has its own caret, invisible except while that line is typed.
        css.append(f"@keyframes h{index}{{{frames}}}.hc{index}{{animation:h{index} {n(length)}s step-end {n(start)}s}}")
        out.append(
            f'<rect class="accent hc hc{index}" y="{n(y - size * 0.82)}" width="{n(advance * 0.9)}" height="{n(size * 1.05)}"/>'
        )
    return "".join(out), y, "".join(css), clock


def terminal(layout: Layout, y: float, config: dict, start: float) -> tuple[str, float, str]:
    """A session typed once. Without animation support the finished text is shown."""
    rng = random.Random(3)
    size, advance = layout.term_font, layout.term_font * 0.602
    pad, bar, row = 16, 30, size * 1.65
    prompt, lines = config["prompt"], config["lines"]
    rows = sum(2 if line.get("output") else 1 for line in lines) + 1
    height = bar + pad * 1.6 + rows * row
    left = pad
    out = [
        f'<rect x=".5" y="{n(y + .5)}" width="{layout.term_width - 1}" height="{n(height)}" rx="8" class="panel" opacity=".9"/>'
        f'<rect x=".5" y="{n(y + .5)}" width="{layout.term_width - 1}" height="{n(height)}" rx="8" class="line"/>'
        f'<path class="line" d="M1 {n(y + bar)}H{layout.term_width - 1}"/>',
        text(layout.term_width / 2, y + 19.5, prompt.split(":")[0] + ": ~", "mute mono", 11.5, ' text-anchor="middle"'),
    ]

    def fixed(x, baseline, content, cls, delay) -> str:
        style = f' textLength="{n(len(content) * advance)}" style="animation-delay:{n(delay)}s"'
        return text(x, baseline, content, f"{cls} mono k", size, style)

    clock, baseline = start + 0.7, y + bar + pad * 0.6 + size
    caret: list[tuple[float, float, float]] = []  # (time, x, baseline)
    typed_from = left + (len(prompt) + 1) * advance
    for index, line in enumerate(lines):
        shown_at = start if index == 0 else clock
        out.append(fixed(left, baseline, prompt, "accent", shown_at))
        caret.append((shown_at, typed_from, baseline))
        if index:
            clock += 0.9
        for column, char in enumerate(line["command"]):
            clock += rng.uniform(0.07, 0.17)
            x = typed_from + column * advance
            if char != " ":
                out.append(text(x, baseline, char, "text mono k", size, f' style="animation-delay:{n(clock)}s"'))
            caret.append((clock, x + advance, baseline))
        clock += 0.45
        baseline += row
        if line.get("output"):
            out.append(fixed(left, baseline, line["output"], "soft", clock))
            baseline += row
        clock += 0.02
    out.append(fixed(left, baseline, prompt, "accent", clock))
    caret.append((clock, typed_from, baseline))

    # The caret rests at its final position; keyframes replay how it got there.
    steps = "".join(
        f"{n(100 * (t - start) / (clock - start))}%{{transform:translate({n(x - typed_from)}px,{n(b - baseline)}px)}}"
        for t, x, b in caret
    )
    css = (
        "@keyframes k{from{opacity:0}to{opacity:1}}.k{animation:k .01s linear both}"
        f"@keyframes c{{{steps}}}@keyframes blink{{50%{{opacity:0}}}}"
        f".c{{animation:c {n(clock - start)}s step-end {n(start)}s both,blink 1.1s step-end {n(clock)}s infinite}}"
    )
    out.append(
        f'<g class="k" style="animation-delay:{n(start)}s"><rect class="accent c" x="{n(typed_from)}" y="{n(baseline - size * 0.88)}" '
        f'width="{n(advance)}" height="{n(size * 1.15)}"/></g>'
    )
    return "".join(out), y + height, css


def day_range(streak: Streak | None) -> str:
    if not streak or not streak.start or not streak.end:
        return ""

    def fmt(day: date, year: bool) -> str:
        return f"{day.day} {day:%b}" + (f" {day.year}" if year else "")

    if streak.start == streak.end:
        return fmt(streak.end, True)
    return f"{fmt(streak.start, streak.start.year != streak.end.year)} – {fmt(streak.end, True)}"


def number(value: int | None) -> str:
    return "—" if value is None else f"{value:,}"


def days_label(streak: Streak | None) -> str:
    if streak is None:
        return "—"
    return f"{streak.days} day{'' if streak.days == 1 else 's'}"


ROLL = 12  # digits that scroll past before a counter settles


def counter(x: float, y: float, label: str, size: float, key: str, delay: float) -> str:
    """Draw "1,234 days" with digits that roll into place. At rest they show the value."""
    figure, _, unit = label.partition(" ")
    if not figure[0].isdigit():
        return text(x, y, label, "text b", size)
    row, left, wheels = size * 1.2, x, []
    for position, char in enumerate(figure):
        advance = size * (0.58 if char.isdigit() else 0.27)
        middle = left + advance / 2
        if char.isdigit():
            column = "".join(
                f'<tspan x="{n(middle)}" y="{n(y - step * row)}">{(int(char) - step) % 10}</tspan>'
                for step in range(ROLL + 1)
            )
            wheels.append(
                f'<text class="text b r{key}" font-size="{n(size)}" text-anchor="middle" '
                f'style="animation-delay:{n(delay + position * 0.18)}s">{column}</text>'
            )
        else:
            wheels.append(text(middle, y, char, "text b", size, ' text-anchor="middle"'))
        left += advance
    clip = f"n{n(x)}-{n(y)}".replace(".", "_")
    out = (
        f'<clipPath id="{clip}"><rect x="{n(x - 4)}" y="{n(y - size * 0.92)}" '
        f'width="{n(left - x + 8)}" height="{n(size * 1.16)}"/></clipPath>'
        f'<g clip-path="url(#{clip})">{"".join(wheels)}</g>'
    )
    return out + (text(left + size * 0.24, y, unit, "text b", size) if unit else "")


def activity_signal(layout: Layout, y: float, weekly: list[int], today: date) -> tuple[str, float, str]:
    """Weekly contributions as a line that draws itself, then carries a moving pulse."""
    peak = max(weekly)
    top, base, right = y + 40, y + 104, layout.width - 8
    points = [
        (right * i / (len(weekly) - 1), base - (base - top) * value / peak)
        for i, value in enumerate(weekly)
    ]
    line = "M" + "L".join(f"{n(px)} {n(py)}" for px, py in points)
    best = weekly.index(peak)
    px, py = points[best]
    anchor = "end" if px > layout.width * 0.7 else "start"
    shift = -10 if anchor == "end" else 10
    end_x, end_y = points[-1]
    out = [
        text(0, y, "Contributions per week", "soft", layout.small),
        f'<path class="line" d="M0 {n(base)}H{n(right)}"/>',
        f'<path class="area" d="{line}V{n(base)}H0z"/>',
        f'<path class="sig draw" pathLength="1000" d="{line}"/>',
        f'<path class="sig glow" pathLength="1000" d="{line}"/>',
        f'<path class="sig head" pathLength="1000" d="{line}"/>',
        text(px + shift, py + 5, f"Peak: {peak}", "soft", layout.small, f' text-anchor="{anchor}"'),
        f'<circle class="accent ping" cx="{n(end_x)}" cy="{n(end_y)}" r="4"/>',
        f'<circle class="accent" cx="{n(end_x)}" cy="{n(end_y)}" r="4"/>',
    ]
    first = today - timedelta(days=7 * len(weekly) - 1)
    out.append(text(0, base + 20, f"{first:%b %Y}", "mute", layout.small - 0.5))
    out.append(text(layout.width, base + 20, "Today", "mute", layout.small - 0.5, ' text-anchor="end"'))
    css = (
        ".sig{fill:none;stroke-width:2;stroke-linejoin:round}"
        f".draw{{stroke:{DARK['l3']};stroke-dasharray:1000;animation:draw 3.2s ease-in-out .8s backwards}}"
        f".area{{fill:{DARK['l3']};fill-opacity:.12;animation:k 1.4s ease-out 3.4s backwards}}"
        f".head,.glow{{stroke:{DARK['l4']};stroke-dasharray:45 2000;stroke-dashoffset:46;animation:run 8s linear 4.5s infinite}}"
        ".glow{stroke-width:8;stroke-opacity:.22}"
        "@keyframes draw{from{stroke-dashoffset:1000}to{stroke-dashoffset:0}}"
        "@keyframes run{0%{stroke-dashoffset:46}70%,100%{stroke-dashoffset:-1001}}"
        # The pulse reaches today's dot at 70% of the same 8 s cycle, which sets off the ping.
        ".ping{opacity:0;transform-box:fill-box;transform-origin:center;animation:ping 8s ease-out 4.5s infinite}"
        "@keyframes ping{0%,68%{opacity:0;transform:scale(1)}70%{opacity:.6}88%,100%{opacity:0;transform:scale(4)}}"
        f"@media(prefers-color-scheme:light){{.draw{{stroke:{LIGHT['l3']}}}.area{{fill:{LIGHT['l3']}}}"
        f".head,.glow{{stroke:{LIGHT['l4']}}}}}"
    )
    return "".join(out), base + 20, css


def statistics(layout: Layout, y: float, data: ProfileData) -> tuple[str, float, str]:
    out = [section_title(layout, y, "GITHUB ACTIVITY")]
    big, mid, small = (56, 25, layout.small)
    top = y + 58
    since = f"since {data.first_year}" if data.first_year else "unavailable"
    out += [
        counter(-2, top + 12, number(data.lifetime), big, "b", 0.8),
        text(0, top + 38, "Lifetime contributions", "soft", small + 1),
        text(0, top + 57, since, "mute", small),
    ]
    cells = [
        (number(data.last_year), "Last year's contributions", "past 12 months"),
        (number(data.public_repos), "Public repositories", ""),
        (days_label(data.current_streak), "Current streak", day_range(data.current_streak)),
        (days_label(data.longest_streak), "Longest streak", day_range(data.longest_streak)),
    ]
    if layout.narrow:
        columns, grid_y = (0, 190), top + 104
    else:
        columns, grid_y = (330, 600), top - 8
    for i, (value, label, detail) in enumerate(cells):
        x, cy = columns[i % 2], grid_y + (i // 2) * 88
        out.append(counter(x, cy, value, mid, "m", 1.1 + i * 0.25))
        out.append(text(x, cy + 21, label, "soft", small))
        if detail:
            out.append(text(x, cy + 39, detail, "mute", small - 0.5))
    css = "".join(
        f"@keyframes r{key}{{from{{transform:translateY({n(ROLL * size * 1.2)}px)}}to{{transform:none}}}}"
        f".r{key}{{animation:r{key} 2.2s cubic-bezier(.16,.8,.24,1) backwards}}"
        for key, size in (("b", big), ("m", mid))
    )
    y = grid_y + 88 + 39
    if data.updated and any(data.weekly):
        part, y, signal_css = activity_signal(layout, y + 44, data.weekly, data.updated)
        out.append(part)
        css += signal_css
    return "".join(out), y, css


def percent(share: float) -> str:
    return "<0.1%" if share < 0.0005 else f"{share * 100:.1f}%"


def languages(layout: Layout, y: float, data: ProfileData) -> tuple[str, float]:
    out = [section_title(layout, y, "LANGUAGES")]
    y += 26
    if not data.languages:
        return "".join(out) + text(0, y + 8, "Language data unavailable", "mute", layout.small), y + 8
    # Tiny languages keep a visible sliver; the others shrink to make room.
    floored = [max(lang.share, 0.006) for lang in data.languages]
    gap, x = 2, 0.0
    usable = layout.width - gap * (len(floored) - 1)
    out.append(f'<clipPath id="bar"><rect y="{n(y)}" width="{layout.width}" height="10" rx="5"/></clipPath><g clip-path="url(#bar)">')
    for lang, share in zip(data.languages, floored):
        w = usable * share / sum(floored)
        out.append(f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="10" fill="{escape(lang.color)}"/>')
        x += w + gap
    out.append("</g>")
    columns = 2 if layout.narrow else 4
    step = layout.width / columns
    y += 36
    for i, lang in enumerate(data.languages):
        cx, cy = (i % columns) * step, y + (i // columns) * 26
        out.append(f'<circle cx="{n(cx + 5)}" cy="{n(cy - 4.5)}" r="5" fill="{escape(lang.color)}"/>')
        out.append(
            f'<text x="{n(cx + 18)}" y="{n(cy)}" class="text" font-size="{n(layout.small + 0.5)}">{escape(lang.name)}'
            f'<tspan class="mute" dx="7">{escape(percent(lang.share))}</tspan></text>'
        )
    return "".join(out), y + ((len(data.languages) - 1) // columns) * 26


def projects(layout: Layout, y: float, data: ProfileData) -> tuple[str, float]:
    out = [section_title(layout, y, "CURRENTLY WORKING ON")]
    y += 12
    for project in data.projects:
        y += 26
        out.append(text(0, y, project.name, "text b", layout.body + 3))
        for line in wrap(project.description, layout.body - 1, min(layout.width, 640)):
            y += (layout.body - 1) * 1.55
            out.append(text(0, y, line, "soft", layout.body - 1))
        y += 10
    return "".join(out), y - 10


def internship(layout: Layout, y: float, config: dict) -> tuple[str, float]:
    out = [section_title(layout, y, "INTERNSHIP SEARCH")]
    y += 12
    for line in wrap(config["text"], layout.body, layout.width):
        y += layout.body * 1.6
        out.append(text(0, y, line, "text", layout.body))
    y += 34
    facts = [("Status", config["status"]), ("Dates", config["dates"]), ("Field", config["field"])]
    if config.get("contact"):
        facts.append(("Contact", config["contact"]))
    for i, (label, value) in enumerate(facts):
        x, cy = (0, y + i * 27) if layout.narrow else ((0, 160, 365, 625)[i], y)
        vx, vy = (x + 62, cy) if layout.narrow else (x, cy + 22)
        out.append(text(x, cy, label, "mute", layout.small))
        out.append(text(vx, vy, value, "accent b" if i == 0 else "text", layout.body - 1))
    return "".join(out), y + ((len(facts) - 1) * 27 if layout.narrow else 22)


def footer(layout: Layout, y: float, content: str, updated: date | None) -> tuple[str, float]:
    lines = [content]
    if layout.narrow and " · " in content:
        first, second = content.split(" · ", 1)
        lines = [f"{first} ·", second]
    out = []
    for line in lines:
        out.append(text(layout.width / 2, y, line, "mute", 11, ' text-anchor="middle" letter-spacing="1.4"'))
        y += 19
    if updated:
        stamp = f"Data updated {updated.day} {updated:%B %Y}"
        out.append(text(layout.width / 2, y + 3, stamp, "mute", 11, ' text-anchor="middle"'))
        y += 19
    return "".join(out), y - 8


# --- Page --------------------------------------------------------------------


def render(layout: Layout, config: dict, data: ProfileData) -> str:
    body = []
    part, y, header_css, typed_at = header(layout, 14, config)
    body.append(part)
    part, y, terminal_css = terminal(layout, y + 30, config["terminal"], typed_at)
    body.append(part)
    part, y, stats_css = statistics(layout, y + layout.gap, data)
    body.append(part)
    part, y = languages(layout, y + layout.gap, data)
    body.append(part)
    if data.projects:
        part, y = projects(layout, y + layout.gap, data)
        body.append(part)
    if config["internship"]["enabled"]:
        part, y = internship(layout, y + layout.gap, config["internship"])
        body.append(part)
    part, y = footer(layout, y + layout.gap + 12, config["footer"], data.updated)
    body.append(part)

    height = math.ceil(y + 8)
    defs, star_css, stars = shooting_stars(layout, height)
    title = f"{config['name']['first']} {config['name']['last']}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{layout.width}" height="{height}" '
        f'viewBox="0 0 {layout.width} {height}" role="img"><title>{escape(title)}</title>'
        f"{stylesheet(star_css + header_css + terminal_css + stats_css)}<defs>{defs}</defs>"
        f"{night_sky(layout, height)}<g>{stars}</g>{''.join(body)}</svg>\n"
    )
