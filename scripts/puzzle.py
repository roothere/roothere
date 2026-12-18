#!/usr/bin/env python3
"""
FRISK THE GRID — 5x5 interactive Lights Out puzzle for GitHub Profile README.

Clicking any tile in README.md opens a pre-filled GitHub Issue (`puzzle:move:r,c`).
GitHub Actions runs this script to toggle the clicked node and its 4 orthogonal neighbors.
Neutralize all red threat nodes to clear the level and join the Hall of Fame!
"""

from __future__ import annotations

import json
import os
import random
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

REPO = "roothere/roothere"
GRID_SIZE = 5
ROOT = Path(__file__).resolve().parent.parent
STATE_PATH = ROOT / "state" / "puzzle.json"
README_PATH = ROOT / "README.md"

START_MARKER = "<!-- PUZZLE:START -->"
END_MARKER = "<!-- PUZZLE:END -->"

MOVE_RE = re.compile(r"^puzzle:move:([0-4]),([0-4])$")
RESET_RE = re.compile(r"^puzzle:reset$")
USER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")


def toggle(grid: list[list[bool]], r: int, c: int) -> None:
    for dr, dc in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):
        nr, nc = r + dr, c + dc
        if 0 <= nr < GRID_SIZE and 0 <= nc < GRID_SIZE:
            grid[nr][nc] = not grid[nr][nc]


def count_threats(grid: list[list[bool]]) -> int:
    return sum(1 for row in grid for cell in row if cell)


def generate_solvable_grid(level: int, seed: int | None = None) -> list[list[bool]]:
    """Generates a guaranteed-solvable 5x5 grid by applying K distinct toggles to an all-clean board."""
    rng = random.Random(seed)
    steps = min(4 + (level - 1), 8)
    for _ in range(32):
        grid = [[False] * GRID_SIZE for _ in range(GRID_SIZE)]
        coords = [(r, c) for r in range(GRID_SIZE) for c in range(GRID_SIZE)]
        for r, c in rng.sample(coords, steps):
            toggle(grid, r, c)
        if count_threats(grid) >= 4:
            return grid
    # Deterministic fallback (4-move cross)
    grid = [[False] * GRID_SIZE for _ in range(GRID_SIZE)]
    for r, c in ((1, 1), (1, 3), (3, 1), (3, 3)):
        toggle(grid, r, c)
    return grid


def default_state() -> dict:
    return {
        "level": 1,
        "moves": 0,
        "total_clears": 0,
        "grid": generate_solvable_grid(1, seed=4242),
        "recent_moves": [],
        "hall_of_fame": [],
    }


def load_state() -> dict:
    if not STATE_PATH.exists():
        return default_state()
    return json.loads(STATE_PATH.read_text(encoding="utf-8"))


def save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def sanitize_user(raw: str) -> str:
    cleaned = raw.strip().lstrip("@")
    return cleaned if USER_RE.match(cleaned) else "anonymous"


def make_issue_url(title: str, body: str) -> str:
    return (
        f"https://github.com/{REPO}/issues/new"
        f"?title={quote(title, safe='')}&body={quote(body, safe='')}"
    )


def render_puzzle_block(state: dict) -> str:
    grid = state["grid"]
    threats = count_threats(grid)
    level = state["level"]
    moves = state["moves"]
    clears = state.get("total_clears", 0)

    col_headers = ["", "A", "B", "C", "D", "E"]
    rows_html: list[str] = []
    rows_html.append('<table align="center">')
    rows_html.append(
        "  <tr>"
        + "".join(f'<th align="center"><code>{h}</code></th>' for h in col_headers)
        + "</tr>"
    )
    for r in range(GRID_SIZE):
        cells = [f'<td align="center"><code>{r + 1}</code></td>']
        for c in range(GRID_SIZE):
            is_threat = grid[r][c]
            img = "assets/node-threat.svg" if is_threat else "assets/node-clean.svg"
            label = f"{col_headers[c + 1]}{r + 1}"
            title = f"puzzle:move:{r},{c}"
            body = (
                f"Click **Create** below to toggle node `{label}` (and its 4 orthogonal neighbors) "
                f"on **FRISK THE GRID — Level #{level}**.\n\n"
                f"GitHub Actions will update the profile board and close this issue automatically in ~6 seconds."
            )
            href = make_issue_url(title, body)
            alt = f"Threat at {label}" if is_threat else f"Clean node {label}"
            cells.append(
                f'<td align="center"><a href="{href}" title="Toggle {label}">'
                f'<img src="{img}" width="46" height="46" alt="{alt}"/></a></td>'
            )
        rows_html.append("  <tr>" + "".join(cells) + "</tr>")
    rows_html.append("</table>")

    reset_url = make_issue_url(
        "puzzle:reset",
        "Click **Create** below to generate a fresh solvable **FRISK THE GRID** board.",
    )

    lines: list[str] = [
        f'<p align="center"><code>LEVEL #{level}</code> &nbsp;·&nbsp; '
        f'<code>THREATS LEFT: {threats}/25</code> &nbsp;·&nbsp; '
        f'<code>MOVES: {moves}</code> &nbsp;·&nbsp; '
        f'<code>CLEARS: {clears}</code> &nbsp;·&nbsp; '
        f'<a href="{reset_url}"><code>↻ NEW BOARD</code></a></p>',
        "",
        "\n".join(rows_html),
        "",
    ]

    recent = state.get("recent_moves", [])[:5]
    hof = state.get("hall_of_fame", [])[:5]

    if recent:
        recent_str = " · ".join(
            f"[@{m['user']}](https://github.com/{m['user']}) `{m['cell']}`" for m in recent
        )
        lines.append(f'<p align="center"><sub><b>Recent moves:</b> {recent_str}</sub></p>')
    else:
        lines.append(
            '<p align="center"><sub><i>No moves yet on this board — click any node above to make the first move!</i></sub></p>'
        )

    if hof:
        hof_str = " · ".join(
            f"🏆 [@{h['user']}](https://github.com/{h['user']}) (L{h['level']}, {h['moves']} moves)"
            for h in hof
        )
        lines.append(f'<p align="center"><sub><b>Hall of Fame:</b> {hof_str}</sub></p>')

    return "\n".join(lines)


def update_readme(state: dict) -> None:
    content = README_PATH.read_text(encoding="utf-8")
    if START_MARKER not in content or END_MARKER not in content:
        raise RuntimeError("README.md is missing PUZZLE markers")
    before, rest = content.split(START_MARKER, 1)
    _, after = rest.split(END_MARKER, 1)
    block = render_puzzle_block(state)
    updated = f"{before}{START_MARKER}\n{block}\n{END_MARKER}{after}"
    README_PATH.write_text(updated, encoding="utf-8")


def apply_issue_command(state: dict, title: str, actor: str) -> tuple[bool, str]:
    user = sanitize_user(actor)
    clean_title = title.strip()

    if RESET_RE.match(clean_title):
        state["moves"] = 0
        state["grid"] = generate_solvable_grid(state["level"])
        state["recent_moves"] = []
        return (
            True,
            f"🔄 Fresh solvable board generated for **Level #{state['level']}** by @{user}! "
            f"Threats to neutralize: **{count_threats(state['grid'])}**.",
        )

    m = MOVE_RE.match(clean_title)
    if not m:
        return False, ""

    r, c = int(m.group(1)), int(m.group(2))
    col_letter = "ABCDE"[c]
    cell_label = f"{col_letter}{r + 1}"

    toggle(state["grid"], r, c)
    state["moves"] += 1
    threats = count_threats(state["grid"])

    recent = state.get("recent_moves", [])
    recent.insert(0, {"user": user, "cell": cell_label, "ts": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    state["recent_moves"] = recent[:8]

    if threats == 0:
        cleared_level = state["level"]
        cleared_moves = state["moves"]
        state["total_clears"] = state.get("total_clears", 0) + 1
        hof = state.get("hall_of_fame", [])
        hof.insert(0, {"user": user, "level": cleared_level, "moves": cleared_moves})
        state["hall_of_fame"] = hof[:10]
        state["level"] = cleared_level + 1
        state["moves"] = 0
        state["grid"] = generate_solvable_grid(state["level"])
        state["recent_moves"] = []
        return (
            True,
            f"🎉 **GRID CLEANSED!** @{user} neutralized the final threat at `{cell_label}` and cleared **Level #{cleared_level}** in **{cleared_moves} move(s)**!\n\n"
            f"You've been added to the **Hall of Fame** on [roothere's profile](https://github.com/roothere). "
            f"**Level #{state['level']}** is now live!",
        )

    return (
        True,
        f"✅ Toggled node `{cell_label}` (and its neighbors) for @{user}.\n\n"
        f"- **Level:** #{state['level']}\n"
        f"- **Threats remaining:** {threats}/25\n"
        f"- **Moves:** {state['moves']}\n\n"
        f"[Back to profile →](https://github.com/roothere)",
    )


def run_self_tests() -> None:
    st = default_state()
    assert count_threats(st["grid"]) >= 4

    # Reject arbitrary / injection titles
    changed, _ = apply_issue_command(st, "puzzle:move:0,0; rm -rf /", "attacker")
    assert not changed
    changed, _ = apply_issue_command(st, "Normal bug report", "someone")
    assert not changed

    # Solve a 1-move puzzle cleanly and verify Hall of Fame + Level 2 rollover
    st["grid"] = [[False] * GRID_SIZE for _ in range(GRID_SIZE)]
    toggle(st["grid"], 2, 2)
    assert count_threats(st["grid"]) == 5
    changed, msg = apply_issue_command(st, "puzzle:move:2,2", "tester-1")
    assert changed
    assert "GRID CLEANSED" in msg
    assert st["level"] == 2
    assert st["total_clears"] == 1
    assert st["hall_of_fame"][0]["user"] == "tester-1"
    assert count_threats(st["grid"]) >= 4

    # Test reset
    changed, msg = apply_issue_command(st, "puzzle:reset", "tester-2")
    assert changed and "Fresh solvable board" in msg
    print("ALL PUZZLE SELF-TESTS PASSED")


def main() -> int:
    if "--test" in sys.argv:
        run_self_tests()
        return 0

    if "--render" in sys.argv:
        st = load_state()
        save_state(st)
        update_readme(st)
        print("Rendered README.md from state/puzzle.json")
        return 0

    title = os.environ.get("ISSUE_TITLE", "")
    actor = os.environ.get("ISSUE_AUTHOR", "anonymous")
    st = load_state()
    changed, comment = apply_issue_command(st, title, actor)

    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as f:
            f.write(f"handled={'true' if changed else 'false'}\n")
            if comment:
                f.write("comment<<PUZZLE_EOF\n")
                f.write(comment + "\n")
                f.write("PUZZLE_EOF\n")

    if changed:
        save_state(st)
        update_readme(st)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
