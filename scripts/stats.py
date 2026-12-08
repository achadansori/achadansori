"""Render README cards from public GitHub profile and repository data."""
import json
import os
import subprocess
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

owner = os.environ.get("GITHUB_REPOSITORY_OWNER", "achadansori")
assets = Path("assets")


def api(path, *options):
    return json.loads(subprocess.check_output(["gh", "api", *options, path]))


def card(filename, title, body):
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="340" height="165" viewBox="0 0 340 165" role="img">
<title>{title}</title>
<rect width="340" height="165" rx="12" fill="#1a1b27"/>
<g font-family="system-ui, sans-serif" fill="#c0caf5" font-size="13">
<text x="20" y="31" font-size="19" font-weight="700" fill="#7aa2f7">{title}</text>
{body}
</g></svg>'''
    (assets / filename).write_text(svg + "\n")


profile = api(f"users/{owner}")
pages = api(f"users/{owner}/repos?type=owner&per_page=100", "--paginate", "--slurp")
repos = [repo for page in pages for repo in page if not repo["private"]]
originals = [repo for repo in repos if not repo["fork"]]
metrics = [("Public repositories", len(repos)),
           ("Stars earned", sum(repo["stargazers_count"] for repo in originals)),
           ("Repository forks", sum(repo["forks_count"] for repo in originals)),
           ("Followers", profile["followers"])]
lines = []
for i, (label, value) in enumerate(metrics):
    y = 63 + 26*i
    lines.append(f'<text x="20" y="{y}">{label}</text><text x="320" y="{y}" text-anchor="end" font-weight="700">{value:,}</text>')
card("github-stats.svg", "GitHub Stats", "\n".join(lines))

languages = Counter()
for repo in originals:
    languages.update(api(f'repos/{repo["full_name"]}/languages'))
colors = ["#7aa2f7", "#9ece6a", "#bb9af7", "#e0af68", "#7dcfff"]
lines = []
for i, (language, count) in enumerate(languages.most_common(5)):
    y = 58 + i*22
    share = count / languages.total()
    lines.append(f'<text x="20" y="{y}">{escape(language)}</text>'
                 f'<rect x="155" y="{y-8}" width="100" height="6" rx="3" fill="#30354d"/>'
                 f'<rect x="155" y="{y-8}" width="{share*100:.2f}" height="6" rx="3" fill="{colors[i]}"/>'
                 f'<text x="320" y="{y}" text-anchor="end">{share:.1%}</text>')
card("top-languages.svg", "Top Languages", "\n".join(lines) or '<text x="20" y="63">No public language data yet</text>')
