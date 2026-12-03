"""Build the GitHub Pages version of the card index from the Claude artifact page.

Differences from the artifact:
- no Claude capabilities (no AI recognition, no cloud db, no asset upload);
- cards come from cards.json in the repo and are merged automatically on every open;
- the person's own state (checkmarks, notes, edits, removed screenshots, deleted cards)
  lives in this browser (localStorage), with export/import of a backup file;
- installable PWA (manifest + network-first service worker).
"""
import re, shutil, json, pathlib

SRC = pathlib.Path("/home/claude/kartoteka")
DST = pathlib.Path("/home/claude/screenshots-scanner")

s = (SRC / "index.html").read_text()

def rep(a, b, cnt=1):
    global s
    assert a in s, "missing: " + a[:70]
    s = s.replace(a, b, cnt)

def cut(start, end, b=""):
    """Replace everything from start marker up to (not including) end marker."""
    global s
    i = s.index(start); j = s.index(end, i)
    s = s[:i] + b + s[j:]

# ---- head: PWA bits
rep('<meta name="viewport" content="width=device-width,initial-scale=1">',
    '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
    '<meta name="theme-color" content="#000000">\n<link rel="manifest" href="manifest.json">\n'
    '<link rel="icon" href="icon-192.png">\n<link rel="apple-touch-icon" href="apple-touch-icon.png">\n'
    '<meta name="apple-mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-status-bar-style" content="black">')
rep("header.hd{position:sticky;top:0;", "header.hd{position:sticky;top:0;padding-top:env(safe-area-inset-top);")
rep(".band{position:relative;isolation:isolate;padding:6px max(4vw,16px) 90px;",
    ".band{position:relative;isolation:isolate;padding:6px max(4vw,16px) calc(90px + env(safe-area-inset-bottom));")

# ---- top block: no upload, info + backup
cut('<div class="drop" id="drop">', '<section class="think"',
    '''<div class="drop" id="drop">
    <p><b>Нові скріншоти надсилайте в чат Claude.</b> Картки з'являться тут самі, щойно я їх заллю.</p>
    <button class="btn ghost" id="exp">Експорт</button>
    <button class="btn ghost" id="imp">Імпорт</button>
    <input type="file" id="impfile" accept="application/json,.json" hidden>
  </div>
  <div class="status" id="status" aria-live="polite"></div>

  ''')
rep('.drop p{margin:0;flex:1 1 220px;', '.drop p{margin:0;flex:1 1 100%;')

# ---- storage: browser only
cut('async function put(it){', '/* ---------- seed import',
'''async function put(it){saveLocal()}
async function del(id){ls.set(DK,[...new Set([...ls.get(DK,[]),id])]);items=items.filter(i=>i.id!==id);saveLocal();render()}
items=ls.get(LK,[]).map(norm);

''')

# ---- cards.json merge, automatic
cut('/* ---------- seed import', '/* ---------- render',
'''/* ---------- cards from the repo ---------- */
async function syncCards(){
  try{const r=await fetch("cards.json",{cache:"no-store"});const arr=await r.json();
    const m=new Map(items.map(i=>[i.id,i]));const dk=ls.get(DK,[]);let n=0,u=0;
    for(const s of arr){if(dk.includes(s.id))continue;const old=m.get(s.id);
      if(!old){items.push(norm(Object.assign({note:"",done:[]},s)));n++}
      else if((s.v||1)>(old.v||1)){Object.assign(old,{v:s.v,title:s.title,summary:s.summary,items:s.items||old.items,collection:old.collection||s.collection||"",imgs:[...new Set([...(s.imgs||[]),...old.imgs])].filter(u=>!(old.removedImgs||[]).includes(u))});norm(old);u++}}
    items.sort((a,b)=>(b.added||0)-(a.added||0));
    if(n||u){saveLocal();note((ls.get(SK,"")?"Нові картки з чату: ":"Завантажено карток: ")+n+(u?", оновлено "+u:""))}
    ls.set(SK,"done");render();
  }catch(e){if(!items.length)note("Не вдалося завантажити картки. Перевірте інтернет.")}
}
function exportData(){
  const data={app:"kartoteka",exported:new Date().toISOString(),items,deleted:ls.get(DK,[])};
  const blob=new Blob([JSON.stringify(data)],{type:"application/json"});
  const a=document.createElement("a");a.href=URL.createObjectURL(blob);
  a.download="kartoteka-"+new Date().toISOString().slice(0,10)+".json";document.body.appendChild(a);a.click();
  setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},1000);note("Резервну копію збережено у файл.")}
async function importData(file){
  try{const d=JSON.parse(await file.text());if(!d||!Array.isArray(d.items))throw 0;
    const m=new Map(items.map(i=>[i.id,i]));d.items.forEach(x=>{if(x&&x.id)m.set(String(x.id),norm(x))});
    items=[...m.values()].sort((a,b)=>(b.added||0)-(a.added||0));
    if(Array.isArray(d.deleted))ls.set(DK,[...new Set([...ls.get(DK,[]),...d.deleted.map(String)])]);
    saveLocal();render();note("Відновлено карток: "+d.items.length+".");
  }catch(e){note("Це не файл резервної копії картотеки.")}}

''')
s = s.replace("function note(t){", "function note(t){", 1)
if "function note(t)" not in s:
    s = s.replace("/* ---------- render", 'function note(t){$("status").textContent=t}\n/* ---------- render', 1)

# ---- seedbar references in render / events
s = re.sub(r'\n  \$\("seedbar"\)\.hidden=[^\n]*\n  \$\("seedbar"\)\.querySelector\("p"\)[^\n]*', '', s)
cut('/* ---------- events ---------- */', '$("tabs").onclick=',
'''/* ---------- events ---------- */
$("exp").onclick=exportData;
$("imp").onclick=()=>$("impfile").click();
$("impfile").onchange=e=>{const f=e.target.files[0];if(f)importData(f);e.target.value=""};
''')
for a in ['$("seedgo").onclick=importSeed;\n', '$("seedno").onclick=()=>{ls.set(SK,"no");seedNew=0;render()};\n']:
    rep(a, "")
rep("render();checkSeed();setTimeout(checkSeed,4000);",
    'render();syncCards();\nif("serviceWorker" in navigator)navigator.serviceWorker.register("sw.js").catch(()=>{});')
rep("Скріншоти, розкладені по напрямках. Claude читає кожен, склеює каруселі й пропускає дублікати.", "Скріншоти, розкладені по напрямках.") if "Claude читає кожен" in s else None

leftover = [w for w in ["claude.use", "seedgo", "$(\"seedbar\")", "checkSeed", "importSeed", "processBatch", "col.doc"] if w in s]
assert not leftover, leftover
(DST / "index.html").write_text(s)

# ---- data + images
cards = json.loads((SRC / "seed.json").read_text())
(DST / "cards.json").write_text(json.dumps(cards, ensure_ascii=False, indent=0))
shutil.copytree(SRC / "seed", DST / "seed", dirs_exist_ok=True)
print("ok", len(cards), "cards")
