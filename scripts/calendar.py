"""Build a self-contained README animation from the owner's contribution calendar."""
import json
import os
import subprocess
from pathlib import Path
from xml.etree import ElementTree

query = """
query($login:String!) {
  user(login:$login) {
    contributionsCollection {
      contributionCalendar { weeks { contributionDays { weekday contributionLevel } } }
    }
  }
}
"""
owner = os.environ.get("GITHUB_REPOSITORY_OWNER", "achadansori")
data = subprocess.check_output(["gh", "api", "graphql", "-f", "query=" + query, "-f", "login=" + owner])
weeks = json.loads(data)["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
levels = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
palette = ["#e1e7ec", "#9be9a8", "#40c463", "#30a14e", "#216e39"]
cells = []
targets = []
for column, week in enumerate(weeks):
    days = sorted(week["contributionDays"], key=lambda day: day["weekday"], reverse=bool(column % 2))
    for day in days:
        x, y = 76 + column * 14, 42 + day["weekday"] * 14
        level = levels.index(day["contributionLevel"])
        cells.append(f'<rect class="l{level}" x="{x}" y="{y}" width="11" height="11" rx="2" fill="{palette[level]}"/>')
        if level:
            targets.append((len(cells) - 1, x + 5, y + 3))

duration = 2 + .6 * len(targets)
def animation(attribute, values, times, discrete=False):
    mode = 'discrete' if discrete else 'linear'
    return (f'<animate attributeName="{attribute}" values="{values}" keyTimes="{times}" '
            f'calcMode="{mode}" dur="{duration:.2f}s" repeatCount="indefinite"/>')

positions = [(0, 74, 47)]
chips = []
for index, (cell, x, y) in enumerate(targets):
    impact = 1 + index * .6
    positions.extend([(impact - .15, x, y - 6), (impact, x, y), (impact + .12, x, y - 4)])
    timing = f'0;{impact/duration:.6f};{(impact+.22)/duration:.6f};1'
    cells[cell] = cells[cell][:-2] + '>' + animation("opacity", "1;0;0;0", timing, True) + '</rect>'
    chips.append(f'<g transform="translate({x} {y})" opacity="0" fill="#42ba72">' +
                 animation("opacity", "0;1;0;0", timing, True) +
                 '<path d="M-6 -2l-4 -3 2 5z M1 -6l2 -4 1 5z M5 0l5 -2 -3 4z"/></g>')

positions.append((duration, positions[-1][1], positions[-1][2]))
motion = '<animateTransform attributeName="transform" type="translate" values="' + ';'.join(
    f'{x} {y}' for _, x, y in positions) + '" keyTimes="' + ';'.join(
    f'{t/duration:.6f}' for t, _, _ in positions) + f'" dur="{duration:.2f}s" repeatCount="indefinite"/>'
robot = Path("scripts/robot.svg").read_text()
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {90+14*len(weeks)} 146" role="img">'
       '<title>Demolition robot breaking GitHub contribution squares</title>'
       '<style>@media(prefers-color-scheme:dark){.l0{fill:#262e36}}</style>' +
       ''.join(cells + chips) + '<g>' + motion + robot + '</g></svg>')
ElementTree.fromstring(svg)
Path("assets/contribution-robot.svg").write_text(svg + "\n")
