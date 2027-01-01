"""Versioned model design AST compiled to static, inspectable source."""
import html,json,re,hashlib
from project_artifact import canonical,unique_pairs,InvalidProject
from judge_described_build import EMPTY_JS,UNSUPPORTED,validate_described_project

DESIGN_DEVELOPER=("Phantom website design v2. Design an original static website for the user's reviewed public brief. "
 "Return a single concise JSON design object matching the supplied schema: title, summary, hero_heading, hero_body, "
 "theme, layout, sections. Choose a coherent theme and layout. Make meaningful, specific section headings, body text "
 "and cards for this brief. Use 2-3 sections, up to 3 cards each; use [] where cards are unnecessary. "
 "Write concise readable copy, ideally 600-900 visible tokens maximum, no markup or code, links, credentials, forms, "
 "network, external actions, financial operations, or deployment. Do not invent actual company facts: fictional examples "
 "or user-provided public facts only. The app compiles your design into offline HTML/CSS; never claim to execute or deploy.")
THEMES={
 "midnight":("#111827","#e5eef8","#1e293b","#a5f3fc"),
 "garden":("#eef5e9","#193b24","#ffffff","#216946"),
 "warm":("#fff5e6","#3a291e","#fffdf8","#8a3c18"),
 "ocean":("#e9f4ff","#172c46","#ffffff","#175c9b")
}
LAYOUTS=("editorial","grid","stack")
def obj(fields):return {"type":"object","properties":fields,"required":list(fields),"additionalProperties":False}
STR={"type":"string"}
CARD=obj({"heading":STR,"body":STR})
SECTION=obj({"heading":STR,"body":STR,"cards":{"type":"array","items":CARD}})
DESIGN_SCHEMA=obj({"title":STR,"summary":STR,"hero_heading":STR,"hero_body":STR,
 "theme":{"type":"string","enum":list(THEMES)},"layout":{"type":"string","enum":list(LAYOUTS)},
 "sections":{"type":"array","items":SECTION}})
def response_format():return {"type":"json_schema","json_schema":{"name":"phantom_static_design_v2","schema":DESIGN_SCHEMA,"strict":True}}

def clean(value,limit):
 if not isinstance(value,str) or not value.strip() or len(value.encode())>limit or any(ord(c)<32 or 127<=ord(c)<160 for c in value):
  raise InvalidProject("Invalid design text")
 if UNSUPPORTED.search(value) or re.search(r"(?i)(?:www\.|[a-z0-9-]+\.(?:com|org|net|io|dev|app|edu|gov)\b|[a-z0-9._%+-]+@[a-z0-9.-]+)",value):
  raise InvalidProject("Unsupported design content")
 # Model strings are plain data, never inserted into attributes, CSS or raw HTML.
 return value.strip()
def exact(value,keys):
 if not isinstance(value,dict) or set(value)!=set(keys):raise InvalidProject("Unexpected design fields")
def compile_design(raw):
 try:s=json.loads(raw,object_pairs_hook=unique_pairs)
 except (ValueError,TypeError,RecursionError):raise InvalidProject("Invalid design object")
 exact(s,DESIGN_SCHEMA["properties"])
 if not isinstance(s["theme"],str) or s["theme"] not in THEMES or not isinstance(s["layout"],str) or s["layout"] not in LAYOUTS:
  raise InvalidProject("Unknown design theme or layout")
 for k,n in (("title",100),("summary",300),("hero_heading",120),("hero_body",350)):s[k]=clean(s[k],n)
 if not isinstance(s["sections"],list) or not 1<=len(s["sections"])<=4:raise InvalidProject("Invalid design section count")
 for sec in s["sections"]:
  exact(sec,("heading","body","cards"));sec["heading"]=clean(sec["heading"],100);sec["body"]=clean(sec["body"],350)
  if not isinstance(sec["cards"],list) or len(sec["cards"])>3:raise InvalidProject("Invalid design card count")
  for card in sec["cards"]:
   exact(card,("heading","body"));card["heading"]=clean(card["heading"],90);card["body"]=clean(card["body"],260)
 e=lambda t:html.escape(t,quote=True)
 blocks=[]
 for sec in s["sections"]:
  cards="".join('<article class="card"><h3>'+e(c["heading"])+'</h3><p>'+e(c["body"])+'</p></article>' for c in sec["cards"])
  blocks.append('<section class="panel"><h2>'+e(sec["heading"])+'</h2><p>'+e(sec["body"])+'</p><div class="cards">'+cards+'</div></section>')
 index='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'+e(s["title"])+'</title><link rel="stylesheet" href="style.css"></head><body><main class="site '+s["layout"]+'"><header class="hero"><small>'+e(s["title"])+'</small><h1>'+e(s["hero_heading"])+'</h1><p>'+e(s["hero_body"])+'</p></header><div class="sections">'+"".join(blocks)+'</div></main></body></html>'
 bg,fg,panel,accent=THEMES[s["theme"]]
 css=f"body{{background:{bg};color:{fg};line-height:1.6}}.site{{max-width:1040px;margin:0 auto;padding:clamp(10px,3vw,36px)}}.hero{{padding:clamp(24px,6vw,68px) 0}}.hero small{{color:{accent};letter-spacing:.11em;text-transform:uppercase;font-weight:750}}h1{{font-size:clamp(30px,6vw,62px);line-height:1.08;margin:14px 0}}h2,h3{{line-height:1.25}}.hero p{{max-width:65ch;font-size:1.15rem}}.sections,.cards{{display:grid;gap:16px}}.panel,.card{{background:{panel};border-radius:18px;padding:clamp(16px,3vw,28px)}}.panel h2{{color:{accent};margin:0}}.card{{border:1px solid {accent};padding:16px}}.card h3{{margin:0}}.grid .sections,.editorial .cards{{grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr))}}.stack .cards{{grid-template-columns:1fr}}.editorial .sections{{gap:28px}}@media(max-width:500px){{.site{{padding:4px}}.sections,.cards{{grid-template-columns:1fr}}}}"
 project={"title":s["title"],"summary":s["summary"],"files":{"index.html":index,"style.css":css,"app.js":EMPTY_JS}}
 # Preserve the independent strict static source validator.
 project=validate_described_project(canonical(project))
 provenance={"method":"model-designed-spec/compiled-static-source/v2","compiler":"phantom-design-v2","design_sha256":hashlib.sha256(canonical(s).encode()).hexdigest(),"design_spec":s}
 return project,provenance
