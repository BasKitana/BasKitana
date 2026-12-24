from collections import Counter
import hashlib
from datetime import date, timedelta
from html import escape
from pathlib import Path
import json, os, random, re, subprocess, tempfile, urllib.request
import yaml

owner = "BasKitana"
base = f"https://github.com/{owner}"

def public(url):
    with urllib.request.urlopen(url, timeout=35) as response:
        return response.read().decode()

def repositories(folder):
    if os.getenv("LOCAL_HISTORY"):
        yield from sorted(Path(os.environ["LOCAL_HISTORY"]).glob("*.git"))
        return
    for page in range(1, 101):
        request = urllib.request.Request(
            f"https://api.github.com/users/{owner}/repos?type=owner&per_page=100&page={page}",
            headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"]})
        with urllib.request.urlopen(request, timeout=30) as response:
            batch = json.load(response)
        for r in batch:
            if r["fork"] or r["disabled"] or r["private"] or not r["size"] or r["name"].lower()==owner.lower():
                continue
            target = Path(folder) / (r["name"] + ".git")
            subprocess.run(["git","clone","-q","--bare",f'{base}/{r["name"]}.git',str(target)],check=True)
            yield target
        if len(batch)<100:
            break

catalog = yaml.safe_load(public("https://raw.githubusercontent.com/github-linguist/linguist/main/lib/linguist/languages.yml"))
extensions = {}
filenames = {}
interpreters = {}
for name, meta in catalog.items():
    if meta["type"] in ("programming","markup"):
        for interpreter in meta.get("interpreters", []):
            interpreters.setdefault(interpreter, name)
        for ext in meta.get("extensions", []):
            extensions.setdefault(ext, name)
        for filename in meta.get("filenames", []):
            filenames.setdefault(filename, name)
extensions.update({".md":None,".html":"HTML",".htm":"HTML",".txt":None,".json":None,".svg":None,".ts":"TypeScript",".tsx":"TypeScript",".jsx":"JavaScript",".js":"JavaScript",".h":"C",".ps1":"PowerShell",".sh":"Shell",".css":"CSS",".py":"Python",".lua":"Lua",".cpp":"C++"})
skip = re.compile(r"(^|/)(vendor|third[_-]?party|deps|node_modules|dist|build|target|generated|venv|\.venv|\.next|coverage|__pycache__)/|\.min\.|\.generated\.|\.g\.cs$|\.pb\.|\.bundle\.",re.I)
languages = Counter()
tools = Counter()
seen = set()
aliases = {"cv2":"OpenCV","mediapipe":"MediaPipe","pyautogui":"PyAutoGUI","numpy":"NumPy","flask":"Flask","pandas":"pandas","ollama":"Ollama","openai":"OpenAI SDK","rich":"Rich","pytest":"pytest","psutil":"psutil","yaml":"PyYAML","pydantic":"Pydantic","sentence_transformers":"Sentence Transformers","pyttsx3":"pyttsx3","speech_recognition":"SpeechRecognition","torch":"PyTorch","requests":"Requests","dotenv":"python-dotenv","matplotlib":"Matplotlib","next":"Next.js","react":"React","tailwindcss":"Tailwind CSS","playwright":"Playwright","three":"Three.js","eslint":"ESLint","framer-motion":"Framer Motion","zod":"Zod","@supabase/supabase-js":"Supabase","@supabase/ssr":"Supabase","pyyaml":"PyYAML","sentence-transformers":"Sentence Transformers"}
aliases.update({"anthropic":"Anthropic SDK","edge_tts":"Edge TTS","httpx":"HTTPX","mss":"MSS","pil":"Pillow","playsound":"playsound","whisper":"Whisper","sqlite3":"SQLite","win32com":"pywin32","win32serviceutil":"pywin32","pywintypes":"pywin32","unittest":"unittest","send2trash":"send2trash"})
def scan(repo):
    def log(*args):
        return subprocess.check_output(["git","-C",str(repo),"log","--branches","--no-merges","--author=^BasKitana <","--author=^Bassam Kitana <",*args],encoding="utf8",errors="replace")
    paths=set()
    for record in log("--format=commit:%H","--numstat","--find-renames").splitlines():
        if record.startswith("commit:"):
            key=record[7:]
            fresh=key not in seen
            seen.add(key)
            continue
        if not record or not fresh:
            continue
        added,_,path=record.split("\t",2)
        path=re.sub(r"\{[^{}]* => ([^{}]*)\}",r"\1",path).split(" => ")[-1]
        if not added.isdigit() or not int(added) or skip.search(path):
            continue
        if repo.stem=="SmartPaste-AI" and path in ("include/json.hpp","include/httplib.h"):
            continue
        file=Path(path)
        lang=filenames.get(file.name) or extensions.get(file.suffix)
        if not lang and not file.suffix:
            blob = subprocess.run(["git","-C",str(repo),"cat-file","blob",f"{key}:{path}"],capture_output=True)
            if blob.stdout.startswith(b"#!"):
                command = blob.stdout.split(b"\n",1)[0][2:].decode(errors="replace").split()
                lang = next((interpreters[Path(word).name] for word in command if Path(word).name in interpreters), None)
        if lang:
            languages[lang]+=int(added)
        if lang or file.name.lower() in ("package.json","requirements.txt","requirements-dev.txt","pyproject.toml","cargo.toml"):
            paths.add(path)
    if not paths:
        return
    found=set()
    manifest=False
    for line in log("--format=","-U0","--no-color","--",*sorted(paths)).splitlines():
        if line.startswith("+++ b/"):
            manifest=Path(line[6:]).name.lower() in ("package.json","requirements.txt","requirements-dev.txt","pyproject.toml","cargo.toml")
        if not line.startswith("+") or line.startswith("+++"):
            continue
        text=line[1:].strip()
        match=re.match(r'(?:from|import)\s+([\w]+)|"([@\w./-]+)"\s*:\s*"[~^\d]|([\w.-]+)(?:[=<>~!]|$)', text)
        if match and (match[1] or manifest):
            pkg=next(x for x in match.groups() if x).lower()
            if pkg in aliases:
                found.add(aliases[pkg])
            elif match[3] and re.fullmatch(r"[a-z0-9_.-]+",pkg):
                found.add(pkg)
            elif match[2] and not pkg.startswith("@types/") and pkg not in ("version","node","typescript") and re.fullmatch(r"[@a-z0-9./_-]+",pkg):
                found.add(pkg)
        for tool in re.findall(r"\b(?:wezterm|herdr|codex|claude|ollama|docker|cmake|msvc|ffmpeg|git)\b",text,re.I):
            found.add({"wezterm":"WezTerm","msvc":"MSVC","ffmpeg":"FFmpeg","cmake":"CMake"}.get(tool.lower(),tool.capitalize()))
    tools.update(sorted(found))

with tempfile.TemporaryDirectory() as folder:
    for repo in repositories(folder):
        scan(repo)
if not languages:
    raise ValueError("No matching authored code")
print(languages,tools)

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
<text x="50" y="154" font-size="24" fill="#7ce7b3" letter-spacing="-.5">Applied AI Engineer</text></svg>''')

calendar = public(f"https://github.com/users/{owner}/contributions")
cells = sorted((date.fromisoformat(d),int(level)) for d,level in re.findall(r'data-date="([0-9-]+)"[^>]*data-level="([0-4])"',calendar))
if not 360 <= len(cells) <= 371 or (cells[-1][0]-cells[0][0]).days != len(cells)-1:
    raise ValueError("Incomplete contribution calendar")
origin = cells[0][0] - timedelta(days=(cells[0][0].weekday()+1)%7)
colors = ["#ebedf0","#9be9a8","#40c463","#30a14e","#216e39"]
grid = ['''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="182" viewBox="0 0 960 182">
<style>
text{font:14px -apple-system,Segoe UI,Arial,sans-serif;fill:#59636e}
.zero{fill:#ebedf0}
@media(prefers-color-scheme:dark){text{fill:#99a5b2}.zero{fill:#1c252f}}
@keyframes add{from{opacity:0}to{opacity:1}}
@media(prefers-reduced-motion:no-preference){.day{animation:add .65s ease-out both}}
</style>''']
def square(x,y,level,attrs=""):
    style = 'class="zero"' if not level else f'fill="{colors[level]}"'
    grid.append(f'<rect x="{x}" y="{y}" width="14" height="14" rx="3" {style} {attrs}/>')
for row,label in [(1,"Mon"),(3,"Wed"),(5,"Fri")]:
    grid.append(f'<text x="0" y="{36+17*row}">{label}</text>')
active_days = sum(bool(level) for _,level in cells)
shown = 0
for day,level in cells:
    col,row = divmod((day-origin).days,7)
    x,y=45+17*col,24+17*row
    if day.day==1 and x<930:
        grid.append(f'<text x="{x}" y="15">{day:%b}</text>')
    square(x,y,0)
    if level:
        square(x,y,level,f'class="day" style="animation-delay:{shown*7/active_days:.3f}s"')
        shown += 1
for i in range(5):
    square(825+17*i,158,i)
grid.append('<text x="785" y="170">Less</text><text x="916" y="170">More</text></svg>')
save("activity.svg","\n".join(grid))

total=sum(languages.values())
main=languages.most_common(3)
other=total-sum(n for _,n in main)
palette = ["#63bf53","#4194f5","#f4c443","#abb3bf"]
bar=['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="14" viewBox="0 0 960 14"><clipPath id="pill"><rect width="960" height="14" rx="7"/></clipPath><g clip-path="url(#pill)">']
x=0
labels=[]
for i,(lang,n) in enumerate(main+[("Other",other)]):
    rank=3 if lang=="Other" else i
    width=960*n/total
    bar.append(f'<rect x="{x:.2f}" width="{width:.2f}" height="14" fill="{palette[rank]}"/>')
    x+=width
    dot="🟢🔵🟡⚪"[rank]
    labels.append(f"{dot} **{lang}**&nbsp;{n/total:.1%}")
chart="".join(bar)+"</g></svg>"
save("languages.svg",chart)
version=hashlib.sha256(chart.encode()).hexdigest()[:12]
legend=" &nbsp;&nbsp; ".join(labels)

md = ["![Bassam Kitana · Applied AI Engineer](profile.svg?v=applied)", "", "I build **AI agents** and integrate **language models and computer vision** into everyday software so people can automate repetitive work.", "",
      "### Top Projects", ""]
for name,title,desc in [
    ("neptune-setup","Neptune","Command your AI agents and run project shells side by side in one terminal."),
    ("SmartPaste-AI","SmartPaste AI","Copy a question. Hit Ctrl+Shift+A. A local model types the answer right where you work."),
    ("ArcHand","ArcHand","Turn your webcam into a mouse. Steer with your wrist, pinch to click, and hold to drag.")]:
    md += [f"**[{title}]({base}/{name})** &nbsp; {desc}", ""]
md += ["### Contributions", "", "![GitHub contribution calendar, from less to more](activity.svg)", "",
       "### Languages", "", f"![Share of lines added](languages.svg?v={version})", "", legend, ""]
md += [f"<details><summary>View all languages and line counts</summary>", "",
       "| Language | Lines added | Share |","|---|---:|---:|"]
for lang,n in languages.most_common():
    md.append(f"| {lang} | {n:,} | {n/total:.2%} |")
md += ["",f"{total:,} lines added across public, non-fork repositories. Counts non-merge commits by Bassam Kitana or BasKitana across branches, including later edits and deletions. Known third-party and generated files are excluded.", "", "</details>","", "### Tools", ""]
if "Python" in languages:
    tools["Python"] = 1
preferred="OpenAI SDK|Anthropic SDK|Ollama|Sentence Transformers|Whisper|OpenCV|MediaPipe|NumPy|pandas|Pydantic|Flask|SQLite|HTTPX|pytest|Playwright|Git".split("|")
limit = len(preferred)
ordered=sorted((t for t in tools if t.casefold() != "herdr"),key=lambda t:(preferred.index(t) if t in preferred else len(preferred),-tools[t],t.lower()))
def tiles(items):
    icons=[]
    for name in items:
        slug=re.sub("[^a-z0-9]+","-",name.lower()).strip("-")
        path=Path("tools") / (slug+".svg")
        if not path.exists():
            label=escape(name)
            fit=' textLength="108" lengthAdjust="spacingAndGlyphs"' if len(name)>14 else ""
            save(path,f"""<svg xmlns="http://www.w3.org/2000/svg" width="116" height="102" viewBox="0 0 116 102">
<style>text{{font:500 13px -apple-system,Segoe UI,Arial,sans-serif;fill:#24292f;text-anchor:middle}}@media(prefers-color-scheme:dark){{text{{fill:#e6edf3}}}}</style>
<rect x="30" y="3" width="56" height="56" rx="14" fill="#fafbfc" stroke="#d9dfe6"/>
<path d="M58 15l15 8v16l-15 8-15-8V23zM43 23l15 8 15-8M58 31v16M50 19l15 8" fill="none" stroke="#2563b6" stroke-width="2" stroke-linejoin="round"/>
<text x="58" y="78"{fit}>{label}</text></svg>""")
        icons.append(f'<img src="{path.as_posix()}" width="100" alt="{escape(name)}">')
    return '<p align="center">\n'+"\n".join(icons)+"\n</p>"
md += [tiles(ordered[:limit]), ""]
if len(ordered)>limit:
    md += [f"<details><summary>View {len(ordered)-limit} more tools and libraries</summary>","",tiles(ordered[limit:]),"",
           "Detected from imports, dependencies and tool references in public code history. Some tools leave no trace in Git.", "", "</details>", ""]
md += ['''---
<h3 align="center">Get in touch</h3>
<p align="center">
  <a href="https://www.linkedin.com/in/bassamkitana/"><img src="linkedin.svg" width="144" alt="LinkedIn · bassamkitana"></a>
  <a href="mailto:bassamo2007@gmail.com"><img src="gmail.svg" width="144" alt="Gmail · bassamo2007"></a>
</p>
''']
save("README.md","\n".join(md))
