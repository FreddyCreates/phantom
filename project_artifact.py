"""Bounded static source bundles. Never execute or fetch generated code."""
import hashlib, html, io, json, re, zipfile
from html.parser import HTMLParser

FILES=("index.html","style.css","app.js")
LIMITS={"index.html":10000,"style.css":10000,"app.js":10000}
class InvalidProject(ValueError): pass

def canonical(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":"))
def digest(raw):return hashlib.sha256(raw).hexdigest()
def unique_pairs(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise InvalidProject("Duplicate project field")
        out[k]=v
    return out

def validate_project(raw):
    try:p=json.loads(raw,object_pairs_hook=unique_pairs)
    except (ValueError,TypeError,RecursionError):raise InvalidProject("Model must return one valid project JSON object")
    if not isinstance(p,dict) or set(p)!={"title","summary","files"} or not isinstance(p["files"],dict) or set(p["files"])!=set(FILES):raise InvalidProject("Project requires exactly index.html, style.css and app.js")
    for name,limit in (("title",120),("summary",1200)):
        v=p[name]
        if not isinstance(v,str) or not v.strip() or len(v.encode())>limit or "\0" in v:raise InvalidProject("Invalid project description")
    for name in FILES:
        v=p["files"][name]
        if not isinstance(v,str) or not v.strip() or "\0" in v or len(v.encode())>LIMITS[name]:raise InvalidProject("Empty or oversized project source")
    if not re.search(r"<(?:html|body|main|section|div)\b",p["files"]["index.html"],re.I):raise InvalidProject("No static HTML entry point")
    # Source may be reviewed and downloaded, never run here. Require same-directory
    # static links in the model contract; reject external resource declarations.
    if re.search(r"(?:https?:\s*//|(?<!:)//[^\s/]+\.[a-z]{2,}|@import|\burl\s*\()",p["files"]["index.html"]+"\n"+p["files"]["style.css"],re.I):
        raise InvalidProject("Static project resources must stay offline")
    return p

class InertMarkup(HTMLParser):
    # Drop all attributes except neutral class/id and a few presentation semantics.
    # Links, forms, embeds, custom elements, svg/mathml and executable content never
    # enter the preview; scripts are only available as inspectable source.
    TAGS=set("main section article header footer nav aside div span h1 h2 h3 h4 h5 h6 p ul ol li dl dt dd strong em b i small code pre blockquote table thead tbody tr th td figure figcaption hr br label button input".split())
    VOID={"hr","br","input"}
    DROP=set("script style title head iframe object embed template noscript svg math audio video textarea select".split())
    def __init__(self):super().__init__(convert_charrefs=True);self.parts=[];self.blocked=[];self.depth=0;self.stack=[]
    def handle_starttag(self,tag,attrs):
        if tag in self.DROP:self.blocked.append(tag);return
        if self.blocked or tag not in self.TAGS or self.depth>=40:return
        clean=[]
        for k,v in attrs:
            if k in ("class","id") and v and re.fullmatch(r"[a-zA-Z0-9 _-]{1,160}",v):clean.append(f' {k}="{html.escape(v,quote=True)}"')
            elif k in ("aria-label","placeholder") and v and len(v)<200:clean.append(f' {k}="{html.escape(v,quote=True)}"')
        if tag in ("button","input"):clean.append(" disabled")
        self.parts.append("<"+tag+"".join(clean)+">")
        if tag not in self.VOID:self.stack.append(tag);self.depth+=1
    def handle_endtag(self,tag):
        if self.blocked:
            if self.blocked[-1]==tag:self.blocked.pop()
            return
        if tag in self.stack:
            while self.stack:
                t=self.stack.pop();self.depth-=1;self.parts.append("</"+t+">")
                if t==tag:break
    def handle_startendtag(self,tag,attrs):self.handle_starttag(tag,attrs);self.handle_endtag(tag)
    def handle_data(self,data):
        if not self.blocked:self.parts.append(html.escape(data))
    def output(self):return "".join(self.parts)+"".join("</"+x+">" for x in reversed(self.stack))

def make_preview(p):
    parser=InertMarkup();parser.feed(p["files"]["index.html"]);parser.close()
    # CSS uses original local rules only when all potentially loading or escaping
    # constructs are absent. No remote fonts, URL, imports, escapes, or HTML tags.
    css=p["files"]["style.css"]
    if re.search(r"[<>\\]|@import|url\s*\(|image-set\s*\(|expression\s*\(",css,re.I):css=""
    return '<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; form-action \'none\'; base-uri \'none\'"><style>body{margin:16px;font-family:system-ui}'+css+'</style></head><body>'+parser.output()+'</body></html>' 

def manifest(p):
    files=[{"name":name,"bytes":len(p["files"][name].encode()),"sha256":digest(p["files"][name].encode())} for name in FILES]
    return {"format":"phantom-static-source/v1","title":p["title"],"summary":p["summary"],"entry":"index.html","files":files,"project_sha256":digest(canonical(p).encode()),"status":"review_required","preview":"inert static markup; source JavaScript not executed","deployment":"not deployed"}

def archive(p,generation=None):
    m=manifest(p)
    if generation is not None:m["generation"]=generation
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",compression=zipfile.ZIP_DEFLATED) as z:
        def write(name,data):
            info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
            info.external_attr=0o100644<<16
            info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,data)
        for name in FILES:write(name,p["files"][name].encode())
        write("phantom-manifest.json",canonical(m).encode())
        write("REVIEW.txt","Review every source file before opening or deploying. Phantom did not execute JavaScript or access a host. Deployment is not authorized or performed.\n")
    return buf.getvalue()
