"""Strict model design AST for bounded multipage static sites; no arbitrary code."""
import hashlib,html,io,json,re,zipfile
from project_artifact import canonical,unique_pairs,InvalidProject,make_preview
from judge_design_ast import THEMES,LAYOUTS,SECTION,obj,STR,clean,exact

SITE_DEVELOPER=(
 "Phantom multipage website design v3. Design an original cohesive static website matching the user's reviewed public brief. "
 "Return exactly the supplied JSON schema: title, summary, theme, layout, pages. Use 2-5 distinct useful pages; first slug must be home. "
 "Other slugs: lowercase letters, numbers and single hyphens only. Each page has label, heading, body, and 1-3 distinct sections with up to 2 cards each. "
 "Write specific, concise original copy; avoid repeating home content. Target 600-1200 visible tokens. "
 "No markup, code, URLs, forms, credentials, network, payments, or deployment. Use fictional or user-provided public facts only. "
 "Phantom compiles this into static linked pages; do not claim execution or publication."
)
PAGE=obj({"slug":STR,"label":STR,"heading":STR,"body":STR,"sections":{"type":"array","items":SECTION}})
SITE_SCHEMA=obj({"title":STR,"summary":STR,"theme":{"type":"string","enum":list(THEMES)},"layout":{"type":"string","enum":list(LAYOUTS)},"pages":{"type":"array","items":PAGE}})
MAX_PAGES=5
MAX_SITE_BYTES=75000
SLUG=re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*\Z")
def site_response_format():return {"type":"json_schema","json_schema":{"name":"phantom_multipage_design_v3","schema":SITE_SCHEMA,"strict":True}}
def hash_bytes(b):return hashlib.sha256(b).hexdigest()
def _page_file(slug):return "index.html" if slug=="home" else slug+".html"
def _validate(raw):
 try:s=json.loads(raw,object_pairs_hook=unique_pairs)
 except (ValueError,TypeError,RecursionError):raise InvalidProject("Invalid multipage design object")
 exact(s,SITE_SCHEMA["properties"])
 if not isinstance(s["theme"],str) or s["theme"] not in THEMES or not isinstance(s["layout"],str) or s["layout"] not in LAYOUTS:raise InvalidProject("Unknown site theme or layout")
 s["title"]=clean(s["title"],100);s["summary"]=clean(s["summary"],300)
 pages=s["pages"]
 if not isinstance(pages,list) or not 2<=len(pages)<=MAX_PAGES:raise InvalidProject("A site requires 2-5 pages")
 slugs=set();labels=set()
 for i,p in enumerate(pages):
  exact(p,PAGE["properties"])
  slug=p["slug"]
  if not isinstance(slug,str) or len(slug)>32 or not SLUG.fullmatch(slug) or slug in slugs or slug in {"index","style","brand","phantom-manifest","review"} or (i==0)!=(slug=="home"):raise InvalidProject("Invalid or duplicate page slug")
  slugs.add(slug)
  for k,n in (("label",64),("heading",120),("body",320)):p[k]=clean(p[k],n)
  if p["label"].casefold() in labels:raise InvalidProject("Duplicate page label")
  labels.add(p["label"].casefold())
  sections=p["sections"]
  if not isinstance(sections,list) or not 1<=len(sections)<=3:raise InvalidProject("Invalid page sections")
  for sec in sections:
   exact(sec,("heading","body","cards"));sec["heading"]=clean(sec["heading"],100);sec["body"]=clean(sec["body"],300)
   if not isinstance(sec["cards"],list) or len(sec["cards"])>2:raise InvalidProject("Invalid page cards")
   for card in sec["cards"]:
    exact(card,("heading","body"));card["heading"]=clean(card["heading"],80);card["body"]=clean(card["body"],220)
 return s

def _theme_css(s):
 bg,fg,panel,accent=THEMES[s["theme"]]
 return f"""*{{box-sizing:border-box}}html{{color-scheme:light}}body{{margin:0;background:{bg};color:{fg};font:16px/1.6 system-ui,-apple-system,sans-serif}}a{{color:inherit}}.site{{max-width:1180px;margin:auto;padding:0 clamp(16px,4vw,56px)}}.top{{display:flex;justify-content:space-between;align-items:center;gap:22px;padding:24px 0;border-bottom:1px solid {accent}}}.brand{{font-weight:850;letter-spacing:-.02em;display:flex;align-items:center;gap:10px;text-decoration:none}}.brand-mark{{width:30px;height:30px;border-radius:10px;background:{accent};display:inline-grid;place-items:center;color:{bg};font-size:14px;font-weight:900}}.brand img{{width:32px;height:32px}}.nav{{display:flex;align-items:center;flex-wrap:wrap;gap:6px}}.nav a,.nav span{{text-decoration:none;padding:7px 11px;border-radius:9px;font-size:14px;font-weight:650}}.nav a:hover,.nav .current{{background:{panel};box-shadow:0 0 0 1px {accent}}}.hero{{padding:clamp(40px,7vw,90px) 0;display:grid;grid-template-columns:minmax(0,1fr) minmax(100px,.28fr);gap:24px;align-items:center}}.hero-kicker{{color:{accent};font-weight:800;text-transform:uppercase;letter-spacing:.12em;font-size:12px}}h1{{font-size:clamp(36px,6vw,76px);letter-spacing:-.045em;line-height:1.03;margin:16px 0;overflow-wrap:anywhere}}.hero p{{font-size:clamp(16px,2vw,21px);max-width:62ch}}.hero-art{{min-height:140px;aspect-ratio:1;border-radius:32px;background:linear-gradient(140deg,{panel},{accent});display:grid;place-items:center;border:1px solid {accent};overflow:hidden}}.hero-art img{{width:68%;height:auto}}.hero-art .brand-mark{{width:70px;height:70px;border:2px solid {bg};font-size:32px}}.cta{{display:inline-block;color:{bg};background:{accent};padding:12px 18px;border-radius:12px;text-decoration:none;font-weight:800;margin-top:12px}}.sections{{display:grid;gap:20px;padding-bottom:50px}}.panel{{background:{panel};border-radius:20px;padding:clamp(20px,4vw,36px);border:1px solid {accent}}}.panel h2{{font-size:clamp(21px,3vw,34px);line-height:1.2;color:{accent};margin:0 0 12px}}.panel p{{max-width:75ch}}.cards{{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(min(100%,190px),1fr))}}.card{{border:1px solid {accent};border-radius:14px;padding:18px}}.card h3{{margin:0}}.grid .sections{{grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr))}}.stack .cards{{grid-template-columns:1fr}}.footer{{display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap;border-top:1px solid {accent};padding:24px 0 40px;font-size:14px}}@media(max-width:680px){{.top{{align-items:flex-start;flex-direction:column;gap:15px;padding:18px 0}}.nav{{gap:5px}}.nav a,.nav span{{padding:5px 8px}}.hero{{grid-template-columns:1fr;padding:36px 0;gap:18px}}.hero-art{{max-width:140px;min-height:0;border-radius:20px}}.hero p{{font-size:16px}}.site{{padding:0 16px}}.sections,.grid .sections{{grid-template-columns:1fr}}}}"""
def _brand_svg(s):
 bg,fg,panel,accent=THEMES[s["theme"]]
 # Literal design asset. No model strings, external resources or executable content.
 return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 180"><rect x="8" y="8" width="164" height="164" rx="42" fill="{panel}"/><path d="M90 24 151 90 90 156 29 90Z" fill="{accent}"/><circle cx="90" cy="90" r="25" fill="{bg}"/><circle cx="90" cy="90" r="11" fill="{fg}"/></svg>'
def _html(s,p,preview=False):
 e=lambda t:html.escape(t,quote=True)
 pages=s["pages"];index=pages.index(p);next_page=pages[(index+1)%len(pages)]
 def nav():
  parts=[]
  for item in pages:
   current=" current" if item["slug"]==p["slug"] else ""
   if preview:parts.append(f'<span class="nav-link{current}">{e(item["label"])}</span>')
   else:parts.append(f'<a class="nav-link{current}" href="{_page_file(item["slug"])}"'+(' aria-current="page"' if current else '')+f'>{e(item["label"])}</a>')
  return "".join(parts)
 mark='<span class="brand-mark">◆</span>' if preview else '<img src="brand.svg" width="32" height="32" alt="">'
 art='<span class="brand-mark">◆</span>' if preview else '<img src="brand.svg" alt="" width="180" height="180">'
 brand=f'<span class="brand">{mark}{e(s["title"])}</span>' if preview else f'<a class="brand" href="index.html">{mark}{e(s["title"])}</a>'
 cta=f'<span class="cta">{e(next_page["label"])} →</span>' if preview else f'<a class="cta" href="{_page_file(next_page["slug"])}">{e(next_page["label"])} →</a>'
 blocks=[]
 for sec in p["sections"]:
  cards="".join('<article class="card"><h3>'+e(c["heading"])+'</h3><p>'+e(c["body"])+'</p></article>' for c in sec["cards"])
  blocks.append('<section class="panel"><h2>'+e(sec["heading"])+'</h2><p>'+e(sec["body"])+'</p>'+('<div class="cards">'+cards+'</div>' if cards else '')+'</section>')
 return '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'+e(p["label"])+' · '+e(s["title"])+'</title><link rel="stylesheet" href="style.css"></head><body><main class="site '+s["layout"]+'"><header class="top">'+brand+'<nav class="nav" aria-label="Primary">'+nav()+'</nav></header><section class="hero"><div><small class="hero-kicker">'+e(p["label"])+'</small><h1>'+e(p["heading"])+'</h1><p>'+e(p["body"])+'</p>'+cta+'</div><div class="hero-art">'+art+'</div></section><div class="sections">'+''.join(blocks)+'</div><footer class="footer"><strong>'+e(s["title"])+'</strong><nav class="nav" aria-label="Footer">'+nav()+'</nav></footer></main></body></html>'
def compile_site(raw):
 s=_validate(raw);css=_theme_css(s);files={_page_file(p["slug"]):_html(s,p) for p in s["pages"]};files.update({"style.css":css,"brand.svg":_brand_svg(s)})
 if sum(len(v.encode()) for v in files.values())>MAX_SITE_BYTES:raise InvalidProject("Site output size exceeded")
 project={"title":s["title"],"summary":s["summary"],"files":files}
 generation={"method":"model-designed-spec/compiled-multipage-static-source/v3","compiler":"phantom-site-v3","design_sha256":hash_bytes(canonical(s).encode()),"design_spec":s}
 return project,generation

def site_manifest(project,generation):
 # Recompile, compare every file and exact generation. Never accept arbitrary source.
 if not isinstance(generation,dict) or set(generation)!={"method","compiler","design_sha256","design_spec"}:raise InvalidProject("Missing site design provenance")
 p,g=compile_site(canonical(generation["design_spec"]))
 if p!=project or g!=generation:raise InvalidProject("Site source mismatch")
 files=[{"name":name,"bytes":len(text.encode()),"sha256":hash_bytes(text.encode())} for name,text in sorted(project["files"].items())]
 pages=[{"path":_page_file(x["slug"]),"label":x["label"]} for x in generation["design_spec"]["pages"]]
 return {"format":"phantom-multipage-static/v3","title":p["title"],"summary":p["summary"],"entry":"index.html","pages":pages,"files":files,"project_sha256":hash_bytes(canonical(p).encode()),"generation":g,"status":"review_required","preview":"owned inert per-page preview; no scripts or link navigation","deployment":"not deployed","handoff":{"kind":"static-site","output_directory":".","entry":"index.html","build_command":None,"runtime":None,"approval_required":True,"provider":"not selected"}}
def site_previews(project,generation):
 manifest=site_manifest(project,generation);s=generation["design_spec"];out={}
 for page in s["pages"]:
  path=_page_file(page["slug"]);preview_project={"files":{"index.html":_html(s,page,preview=True),"style.css":project["files"]["style.css"]}}
  out[path]=make_preview(preview_project)
 return out
def site_archive(project,generation):
 manifest=site_manifest(project,generation);buf=io.BytesIO()
 with zipfile.ZipFile(buf,"w",compression=zipfile.ZIP_DEFLATED) as z:
  def write(name,text):
   info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));info.external_attr=0o100644<<16;info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,text.encode())
  for name,text in sorted(project["files"].items()):write(name,text)
  write("phantom-manifest.json",canonical(manifest))
  write("REVIEW.txt","Static website source; review every file and destination before publishing. No deployment or external action has been performed.\n")
 return buf.getvalue()

def node_preview_archive(project,generation):
 # Original site archive stays unchanged; this is an explicitly downloaded
 # local runtime, with the exact exported manifest bound into trusted server code.
 from pathlib import Path
 manifest=site_manifest(project,generation);raw=canonical(manifest)
 template=Path(__file__).with_name("site-preview-node.mjs").read_text(encoding="utf-8")
 marker="__PHANTOM_MANIFEST_SHA256__"
 if template.count(marker)!=1:raise InvalidProject("Local preview runtime unavailable")
 script=template.replace(marker,hash_bytes(raw.encode()))
 runtime=io.BytesIO()
 with zipfile.ZipFile(runtime,"w",compression=zipfile.ZIP_DEFLATED) as z:
  def write(name,value):
   info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));info.external_attr=0o100644<<16;info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,value.encode())
  for name,text in sorted(project["files"].items()):write(name,text)
  write("phantom-manifest.json",raw);write("preview.mjs",script)
  write("PREVIEW.txt","Extract this ZIP into a folder. From that folder run: node preview.mjs\nRequires Node.js 20+; no npm install or account. Open http://127.0.0.1:4173/ on this computer. Ctrl+C stops; preview ends after 30 minutes. If port is busy use node preview.mjs --port 4174.\nLocal static preview only, not a hosted website. No scripts, network calls, credentials, uploads or external deployment. Exact source hashes checked at startup. To publish separately, use the original Project ZIP and review it first.\n")
 return runtime.getvalue()
