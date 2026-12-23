from collections import Counter
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
import urllib.error, base64, json, os, random, urllib.request, re

owner = "BasKitana"
base = f"https://github.com/{owner}"
today = datetime.now(timezone.utc).date()
start = today - timedelta(days=27)
headers = {}
if os.getenv("GH_TOKEN"):
    headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]

def api(path):
    req = urllib.request.Request("https://api.github.com/" + path, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def pages(path):
    for i in range(1, 101):
        rows = api(f"{path}&per_page=100&page={i}")
        yield from rows
        if len(rows) < 100:
            return

repos = [r for r in pages(f"users/{owner}/repos?type=owner")
         if not any(r[k] for k in ("private", "fork", "archived", "disabled"))
         and r["name"].lower() != owner.lower() and r["size"]]
assert repos
languages = Counter()
days = [Counter() for _ in range(28)]
active = Counter()
tools = set()
for repo in repos:
    name = repo["name"]
    path = f"repos/{owner}/{name}"
    languages.update(api(path + "/languages"))
    if repo["has_pages"]:
        tools.add("GitHub Pages")
    try:
        doc = base64.b64decode(api(path + "/readme")["content"]).decode(errors="replace")
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    else:
        for tool in ("Codex", "Claude", "WezTerm", "Herdr", "Ollama", "OpenCV", "MediaPipe", "PyAutoGUI", "MSVC", "Next.js", "Pandas", "Pydantic", "PyTorch", "Docker", "React", "FastAPI", "GitHub Actions"):
            if re.search(r"(?<!\w)" + re.escape(tool) + r"(?!\w)", doc, re.I):
                tools.add(tool)
    if repo["pushed_at"][:10] < str(start):
        continue
    for c in pages(f"{path}/commits?author={owner}&since={start}T00:00:00Z"):
        if len(c["parents"]) > 1:
            continue
        index = (datetime.fromisoformat(c["commit"]["committer"]["date"].replace("Z","+00:00")).date() - start).days
        if 0 <= index < 28:
            stats = api(path + "/commits/" + c["sha"])["stats"]
            days[index].update(commits=1, added=stats["additions"], removed=stats["deletions"])
            active[name] += 1

def save(name, content):
    Path(name).write_text(content, encoding="utf-8")

def canvas(height):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{height}" viewBox="0 0 960 {height}" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Arial,sans-serif">
<rect width="960" height="{height}" rx="22" fill="#080e10"/>'''

rng = random.Random(42)
hero = canvas(220) + '''
<style>@keyframes fall{to{transform:translateY(360px)}}.rain{animation:fall linear infinite}@media(prefers-reduced-motion:reduce){.rain{animation:none}}</style>
<defs><linearGradient id="veil"><stop stop-color="#080e10" stop-opacity=".99"/><stop offset=".43" stop-color="#080e10" stop-opacity=".95"/><stop offset="1" stop-color="#080e10" stop-opacity="0"/></linearGradient>
<clipPath id="frame"><rect width="960" height="220" rx="22"/></clipPath></defs>
<g clip-path="url(#frame)" font-family="Consolas,monospace" font-size="13">'''
for x in range(10,960,17):
    y = rng.randrange(-160,200)
    hero += f'<g transform="translate({x} {y})"><g class="rain" style="animation-duration:{rng.randrange(6,15)}s"><g id="strip{x}">'
    for i in range(14):
        ch = rng.choice("01{}[]()<>+=:;/$#abcdef")
        hero += f'<text y="{i*17-360}" fill="{("#caffea" if i==13 else "#44efa2")}" opacity="{(i+1)**2/196:.2f}">{escape(ch)}</text>'
    hero += '</g>' + ''.join(f'<use href="#strip{x}" y="{dy}"/>' for dy in (-360,360,720)) + '</g></g>'
save("profile.svg",hero+'''</g><rect width="960" height="220" rx="22" fill="url(#veil)"/>
<text x="46" y="112" font-size="64" font-weight="700" letter-spacing="-3" fill="#f5f5f7">Bassam Kitana</text>
<text x="50" y="154" font-size="24" fill="#7ce7b3" letter-spacing="-.5">AI Engineer</text></svg>''')

total = sum(days, Counter())
chart = canvas(238)
for x,label,n,color in [(38,"Commits",total["commits"],"#fff"),(345,"Lines added",total["added"],"#73edac"),(650,"Lines removed",total["removed"],"#ff9b91")]:
    chart += f'<text x="{x}" y="40" fill="#b7c4c6" font-size="19">{label}</text><text x="{x}" y="86" fill="{color}" font-weight="600" font-size="39" letter-spacing="-1">{n:,}</text>'
peak = max(1,max(d["commits"] for d in days))
for i,d in enumerate(days):
    h = 4 + 74*d["commits"]/peak
    chart += f'<rect x="{38+i*32}" y="{187-h}" width="21" height="{h}" rx="3" fill="{("#56dfa0" if d["commits"] else "#354043")}"/>'
for i in (0,7,14,21,27):
    chart += f'<text x="{38+i*32-(39 if i==27 else 0)}" y="218" font-size="16" fill="#b7c4c6">{start+timedelta(days=i):%b %d}</text>'
save("activity.svg",chart+"</svg>")
bar = '<svg xmlns="http://www.w3.org/2000/svg" width="960" height="16" viewBox="0 0 960 16"><clipPath id="pill"><rect width="960" height="16" rx="8"/></clipPath><g clip-path="url(#pill)">'
x = 0
for (lang, count), color in zip(languages.most_common(5), ["#519bff","#52dca1","#ffd461","#ae92ff","#ff9084"]):
    width = 960*count/sum(languages.values())
    bar += f'<rect x="{x}" width="{width}" height="16" fill="{color}"/>'
    x += width
save("languages.svg",bar+f'<rect x="{x}" width="{960-x:.3f}" height="16" fill="#89929b"/></g></svg>')
md = ["![Bassam Kitana · AI Engineer](profile.svg)", "", "I build developer tools, local AI applications, and hands-free interfaces.", "",
      "### Selected work", ""]
for name,title,desc in [
    ("neptune-setup","Neptune","Run coding agents and shells side by side in one terminal."),
    ("SmartPaste-AI","SmartPaste AI","Answer copied questions with a local model in the active Windows app."),
    ("ArcHand","ArcHand","Move, click, and scroll with hand gestures and a webcam.")]:
    md += [f"**[{title}]({base}/{name})** &nbsp; {desc}", ""]
md += ["### Public activity · 28 days", "", f"![{total['commits']} commits, {total['added']} lines added, {total['removed']} removed](activity.svg)", "",
       "<details><summary>Explore weekly totals and commit history</summary>", "", "| Week starting (UTC) | Commits | Lines added | Lines removed |","|---|---:|---:|---:|"]
for i in (21,14,7,0):
    w = sum(days[i:i+7],Counter())
    md.append(f"| {start+timedelta(days=i)} | {w['commits']} | {w['added']:,} | {w['removed']:,} |")
md += ["", " · ".join(f"[{name} ({n})]({base}/{name}/commits?author={owner}&since={start}&until={today})" for name,n in active.most_common()), "",
       "Non-merge commits I authored on default branches of my public projects. Excludes forks, archived repositories and this profile.", "", "</details>", "",
       "### Languages & tools", "", "![Language share by bytes of code](languages.svg)", "", " &nbsp; · &nbsp; ".join(f"**{lang}** {size/sum(languages.values()):.1%}" for lang,size in languages.most_common(5)), "",
       " ".join(f"`{tool}`" for tool in sorted(tools)), "",
       "### Milestones", "", f"[{len(repos)} public projects]({base}?tab=repositories&type=source) &nbsp; · &nbsp; {len(languages)} languages across projects &nbsp; · &nbsp; {sum(bool(d) for d in days)} active days in the last 28", ""]
md += ['''---
<h3 align="center">Get in touch</h3>
<p align="center">
  <a href="https://www.linkedin.com/in/bassamkitana/"><img src="linkedin.svg" width="144" alt="LinkedIn · bassamkitana"></a>
  <a href="mailto:bassamo2007@gmail.com"><img src="gmail.svg" width="144" alt="Gmail · bassamo2007"></a>
</p>
''']
save("README.md","\n".join(md))
