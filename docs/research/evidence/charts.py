"""Draw the three charts used in the README and the research pages. Reads committed totals only.

  python docs/research/evidence/charts.py
"""

from html import escape
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
BLUE, ORANGE, GREY = "#257de0", "#f47230", "#b4b4b4"
INK, SOFT, LINE = "#191919", "#666666", "#e4e4e4"


def text(x, y, words, size=14, colour=INK, anchor="start", weight=400):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{colour}" text-anchor="{anchor}" '
            f'font-weight="{weight}">{escape(words)}</text>')


def bar(x0, x1, y, height, colour):
    """Square at the start, 4px rounded at the end of the value."""
    r, sign = min(4, abs(x1 - x0)), 1 if x1 >= x0 else -1
    return (f'<path fill="{colour}" d="M{x0:.1f},{y} H{x1 - sign * r:.1f} Q{x1:.1f},{y} {x1:.1f},{y + r} '
            f'V{y + height - r} Q{x1:.1f},{y + height} {x1 - sign * r:.1f},{y + height} H{x0:.1f} Z"/>')


def save(name, height, title, notes, body, description):
    notes = [text(24, 58 + 19 * i, note, 13, SOFT) for i, note in enumerate(notes)]
    (HERE / name).write_text("\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 {height}" width="800" height="{height}" '
        f'role="img" aria-label="{escape(description, quote=True)}" font-family="Segoe UI, Arial, sans-serif">',
        f'<rect width="800" height="{height}" fill="#ffffff"/>', text(24, 34, title, 18, weight=600),
        *notes, *body, "</svg>\n"]), encoding="utf-8", newline="\n")


def equal_workload(result):
    n3, a0 = result["primary"]["found"], result["primary"]["a0_found"]
    rows = [("Amount rule", 65), ("Best logistic regression", 372), ("Best shallow tree", 384),
            ("A0, the installed model", a0), ("N3, approved, not active", n3)]
    x = lambda v: 220 + v * 440 / 650
    body = [f'<line x1="220" x2="220" y1="92" y2="{92 + 38 * len(rows)}" stroke="{SOFT}"/>']
    for i, (name, value) in enumerate(rows):
        y = 100 + 38 * i
        body += [text(208, y + 15, name, 14, anchor="end"), bar(220, x(value), y, 22, BLUE if i == 4 else GREY),
                 text(x(value) + 8, y + 16, f"{value}  ({value / 1143:.1%} precision)", 13)]
    save("equal_workload.svg", 310, "Frauds found in the same 1,143 reviews",
         ["Development validation, days 102 to 140: 115,790 payments, 4,551 frauds.",
          "These days also helped choose A0. This is not the final test."], body,
         "Bar chart. " + ", ".join(f"{n}: {v}" for n, v in rows))


def research_windows(table):
    names = ("A0", "A2", "B4", "L5", "N2", "N3")
    x = lambda v: 90 + v * 640 / 1200
    body = []
    for tick in range(0, 1201, 200):
        body += [f'<line x1="{x(tick)}" x2="{x(tick)}" y1="124" y2="418" stroke="{LINE}"/>',
                 text(x(tick), 436, f"{tick:,}", 12, SOFT, "middle")]
    body += [f'<rect x="90" y="96" width="12" height="12" rx="2" fill="{BLUE}"/>', text(108, 107, "All fitting days", 13),
             f'<rect x="230" y="96" width="12" height="12" rx="2" fill="{ORANGE}"/>',
             text(248, 107, "Last 28 fitting days removed", 13)]
    for i, name in enumerate(names):
        y = 130 + 48 * i
        full, late = (table[name][k]["five_seed_mean"] for k in ("full", "late"))
        body += [text(78, y + 24, name, 14, anchor="end", weight=600), bar(90, x(full), y, 17, BLUE),
                 bar(90, x(late), y + 19, 17, ORANGE), text(x(full) + 7, y + 13, f"{full:,.0f}", 12),
                 text(x(late) + 7, y + 32, f"{late:,.0f}", 12)]
    save("research_windows.svg", 452, "Every model finds far fewer frauds without recent fitting days",
         ["Frauds found in 1,848 reviews, mean of five seeds. Reused training days 41 to 100.",
          "A sensitivity test, not a measured reporting delay. Not comparable with days 102 to 140."], body,
         "Paired bars. " + ", ".join(f"{n}: {table[n]['full']['five_seed_mean']:.0f} and "
                                     f"{table[n]['late']['five_seed_mean']:.0f}" for n in names))


def groups(result):
    names = (("card_with_earlier_fraud_0_days", "Card proxy with an earlier fraud"),
             ("first_observed_positive", "First observed positive"), ("card_unseen_in_training", "Card proxy not seen in training"),
             ("region_missing", "Region missing"), ("product_C", "Product C"))
    x = lambda v: 520 + v * 3
    body, rows = [f'<line x1="520" x2="520" y1="92" y2="{92 + 38 * len(names)}" stroke="{SOFT}"/>'], []
    for i, (key, label) in enumerate(names):
        g, y = result["groups"][key], 100 + 38 * i
        change = g["n3"]["found"] - g["a0"]["found"]
        rows.append((label, change))
        body += [text(24, y + 16, label, 14), text(300, y + 16, f"{g['a0']['found']} to {g['n3']['found']}", 13, SOFT, "end"),
                 bar(520, x(change), y, 22, BLUE if change > 0 else ORANGE),
                 text(x(change) + (8 if change > 0 else -8), y + 16, f"{'+' if change > 0 else '−'}{abs(change)}", 13,
                      anchor="start" if change > 0 else "end")]
    save("n3_groups.svg", 310, "Where N3 finds more frauds than A0, and where it finds fewer",
         ["Development validation, days 102 to 140, 1,143 reviews each.",
          "Groups overlap, so they do not add up. No intervals were calculated."], body,
         "Bars left and right of zero. " + ", ".join(f"{n}: {v:+d}" for n, v in rows))


if __name__ == "__main__":
    result = json.loads((HERE.parent / "m4-model-selection/m4b_result.json").read_text(encoding="utf-8"))
    equal_workload(result)
    research_windows(json.loads((HERE / "inventory.json").read_text(encoding="utf-8"))["research_window_results"])
    groups(result)
