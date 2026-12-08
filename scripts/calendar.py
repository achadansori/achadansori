"""Build a self-contained README animation from the owner's contribution calendar."""
import json
import math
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
# The chassis advances one column per week. Arm targets are chassis-relative.
pitch = 15
grid_left = 179
week_times = [0.]
hits = []
for column, week in enumerate(weeks):
    active = sorted(d["weekday"] for d in week["contributionDays"] if d["contributionLevel"] != "NONE")
    span = max(.85, len(active) * .52 + .24)
    for i, row in enumerate(active):
        fraction = (i + .7) / (len(active) + .4)
        hits.append((column, row, week_times[-1] + span * fraction,
                     grid_left + 5.5 - pitch * fraction, 23 + pitch * row))
    week_times.append(week_times[-1] + span)
duration = week_times[-1]

def timeline(times):
    return ";".join(f"{t/duration:.7f}" for t in times)

def transform(kind, values, times):
    return (f'<animateTransform attributeName="transform" type="{kind}" values="{values}" '
            f'keyTimes="{timeline(times)}" dur="{duration}s" repeatCount="indefinite"/>')

def opacity(times, values):
    return (f'<animate attributeName="opacity" values="{values}" keyTimes="{timeline(times)}" '
            f'calcMode="discrete" dur="{duration}s" repeatCount="indefinite"/>')

# Solve shoulder and elbow angles for the tip of the folded breaker.
def pose(x, y):
    dx, dy = (x-4)/.30-273, (y-7)/.30-180
    a = complex(247, -123)
    # Tip relative to elbow before the shoulder and elbow rotations.
    wrist = complex(190, -35) * complex(math.cos(math.radians(46)), math.sin(math.radians(46)))
    b = complex(150, -2) + wrist
    cosine = (dx*dx + dy*dy - abs(a)**2 - abs(b)**2)/(2*abs(a)*abs(b))
    bend = math.acos(cosine)
    shoulder = math.atan2(dy, dx) - math.atan2(abs(b)*math.sin(bend), abs(a)+abs(b)*cosine)
    return (math.degrees(shoulder-math.atan2(a.imag,a.real)),
            math.degrees(bend+math.atan2(a.imag,a.real)-math.atan2(b.imag,b.real)))

frames = [(0., 177, 46)]
impact_map = {}
for column, row, t, x, y in hits:
    frames.extend([(t-.15, x+2, y-7), (t, x, y), (t+.12, x-1, y-5)])
    impact_map[column,row] = t
frames.append((duration, 177, 46))
angles = [pose(x,y) for _,x,y in frames]
times = [t for t,_,_ in frames]
robot = Path("scripts/robot.svg").read_text()
for axis, (pivot, initial) in enumerate([("273 180",6), ("520 57",44)]):
    marker = f'<g transform="rotate({initial} {pivot})">'
    robot = robot.replace(marker, marker + transform("rotate", ";".join(
        f"{pair[axis]:.5f} {pivot}" for pair in angles), times))

# The boom's hydraulic ram connects the stationary mount to the moving lug.
for share, color, width in [(1,"#888",5),(.63,"#30343a",11),(.63,"#ddd",5)]:
    paths = []
    for shoulder, _ in angles:
        angle = math.radians(shoulder)
        lug = complex(197,-68)*complex(math.cos(angle),math.sin(angle))+complex(273,180)
        end = complex(256,214) + share*(lug-complex(256,214))
        paths.append(f"M256 214 L{end.real:.2f} {end.imag:.2f}")
    ram = (f'<path d="{paths[0]}" stroke="{color}" stroke-width="{width}"><animate attributeName="d" '
           f'values="{";".join(paths)}" keyTimes="{timeline(times)}" dur="{duration}s" repeatCount="indefinite"/></path>')
    robot = robot.rstrip()[:-4] + ram + '</g>'

cells = []
for column, week in enumerate(weeks):
    for day in week["contributionDays"]:
        row = day["weekday"]
        x, y = grid_left + pitch*column, 20 + pitch*row
        level = levels.index(day["contributionLevel"])
        tile = f'<rect class="l{level}" x="{x}" y="{y}" width="11" height="11" rx="2" fill="{palette[level]}"'
        if (column,row) in impact_map:
            t = impact_map[column,row]
            cells.append(tile + '>' + opacity([0,t,duration], "1;0;0") + '</rect>')
            cells.append(f'<g transform="translate({x+5} {y+3})" opacity="0" fill="{palette[level]}">' +
                         opacity([0,t,t+.12,duration], "0;1;0;0") +
                         '<path d="M-5 -2l-4 -3 2 5z M1 -5l2 -4 1 5z M5 0l5 -2 -3 4z"/></g>')
        else:
            cells.append(tile + '/>')

drive = transform("translate", ";".join(f"{pitch*i} 0" for i in range(len(week_times))), week_times)
# Extend the grid behind the starting chassis at the same spacing as the calendar.
approach_columns = math.ceil(grid_left / pitch)
view_left = grid_left - approach_columns * pitch - 2
width = (approach_columns + len(weeks)) * pitch
slots = [
    f'<rect class="l0" x="{grid_left + pitch*column}" y="{20 + pitch*row}" '
    'width="11" height="11" rx="2" fill="#e1e7ec"/>'
    for column in range(-approach_columns, 0) for row in range(7)
]
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view_left} -50 {width} 193" role="img">'
       '<title>Demolition robot advancing across the calendar and breaking contribution squares</title>'
       '<style>@media(prefers-color-scheme:dark){.l0{fill:#262e36}}</style>'
       + ''.join(slots) + ''.join(cells) + '<g>' + drive + robot + '</g></svg>')
ElementTree.fromstring(svg)
Path("assets/contribution-robot.svg").write_text(svg + "\n")
