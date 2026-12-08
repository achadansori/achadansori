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
for axis, (link, pivot, initial) in enumerate([("boom", "273 180", 6), ("stick", "520 57", 44)]):
    marker = f'<g id="{link}" transform="rotate({initial} {pivot})">'
    robot = robot.replace(marker, marker.replace(f"rotate({initial} ", f"rotate({angles[0][axis]:.5f} ") + transform("rotate", ";".join(
        f"{pair[axis]:.5f} {pivot}" for pair in angles), times))

def cylinder(name, base, lug, pivot, rotations, barrel_length):
    # Work in the parent link's coordinates so upstream motion carries both pins.
    # Sample the lug arc between poses to keep the rod on the rotating attachment.
    points = []
    stamps = []
    def sample(t, degrees):
        angle = math.radians(degrees)
        end = pivot + (lug - pivot) * complex(math.cos(angle), math.sin(angle))
        points.append(f"M{base.real:g} {base.imag:g} L{end.real:.3f} {end.imag:.3f}")
        stamps.append(t)

    sample(times[0], rotations[0])
    for i in range(1, len(rotations)):
        delta = rotations[i] - rotations[i-1]
        steps = max(1, math.ceil(abs(delta) / 3))
        for step in range(1, steps + 1):
            fraction = step / steps
            sample(times[i-1] + fraction*(times[i]-times[i-1]), rotations[i-1] + fraction*delta)
    motion = (f'<animate attributeName="d" values="{";".join(points)}" keyTimes="{timeline(stamps)}" '
              f'dur="{duration}s" repeatCount="indefinite"/>') if len(set(points)) > 1 else ""
    # The barrel covers a fixed length of the rod and the exposed shaft slides.
    return (f'<g stroke-linecap="round" fill="none"><g stroke="#8694a4" stroke-width="5"><path id="{name}-axis" '
            f'd="{points[0]}">{motion}</path></g>'
            f'<use href="#{name}-axis" stroke="#444b56" stroke-width="10" '
            f'stroke-dasharray="{barrel_length} 1000"/>'
            f'<circle cx="{base.real:g}" cy="{base.imag:g}" r="4" fill="#555e69"/></g>')

for name, base, lug, pivot, rotations, length in [
    ("boom", 253+218j, 472+110j, 273+180j, [a for a, _ in angles], 120),
    ("elbow", 439+96j, 516+20j, 520+57j, [b for _, b in angles], 65),
    ("wrist", 550+40j, 678+32j, 670+55j, [46]*len(times), 74),
]:
    robot = robot.replace(f"<!-- {name}-cylinder -->", cylinder(name, base, lug, pivot, rotations, length))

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
