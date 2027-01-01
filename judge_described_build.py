"""Strict source-only static project contract for reviewed user descriptions."""
import re
from html.parser import HTMLParser
from project_artifact import InvalidProject, validate_project

MAX_DESCRIPTION_BYTES=1600
EMPTY_JS="// Static source only; no executable JavaScript.\n"
DESCRIBED_DEVELOPER=("Create a small, accessible static HTML/CSS prototype matching the user's reviewed description. "
 "Output one JSON object title, summary, files, with exactly index.html, style.css, app.js. "
 "app.js MUST equal exactly "+repr(EMPTY_JS)+". No executable code, scripts, links other than style.css, "
 "forms, credentials, external resources, network, payment, tracking, shell, deployment or action claims. "
 "Use only fictional or user-described public text. Use semantic static HTML and local CSS, no CSS imports, URLs, escapes or external fonts. "
 "Return concise complete JSON under 1200 tokens; no markdown.")
UNSUPPORTED=re.compile(r"(?i)\b(?:fetch|scrap\w*|crawl\w*|exploit\w*|phish\w*|malware|ransomware|credential\w*|api[ -]?key\w*|password\w*|private[ -]?key\w*|secret\w*|token[ -]?steal\w*|wallet[ -]?sign\w*|checkout|payment\w*|banking|log[ -]?in|sign[ -]?in|authenticat\w*|transaction\w*|deploy\w*|execute\w*|javascript|webhook\w*|shell|terminal|remote[ -]?request\w*|database\w*|server[ -]?side|backend)\b|(?:https?://|www\.|(?:sk|pk)[_-][a-z0-9]{12,})")

def description(value):
    if not isinstance(value,str) or not value.strip() or len(value.encode("utf-8"))>MAX_DESCRIPTION_BYTES or any(ord(c)<32 and c not in "\n\t" for c in value):
        raise InvalidProject("Describe a small static website in up to 1600 UTF-8 bytes.")
    value=value.strip()
    if UNSUPPORTED.search(value):
        raise InvalidProject("This builder only supports static website design, without accounts, external services, credentials, executable code or deployment.")
    return value

class StaticMarkup(HTMLParser):
    # Strict source contract, independent from the existing hardened inert preview.
    TAGS=set("html head title body main section article header footer nav aside div span h1 h2 h3 h4 h5 h6 p ul ol li dl dt dd strong em b i small code pre blockquote table thead tbody tr th td figure figcaption hr br label button link meta".split())
    def __init__(self):super().__init__(convert_charrefs=True)
    def handle_decl(self,decl):
        if decl.lower()!="doctype html":raise InvalidProject("Unsupported markup declaration")
    def unknown_decl(self,data):raise InvalidProject("Unsupported markup declaration")
    def handle_pi(self,data):raise InvalidProject("Unsupported markup instruction")
    def handle_starttag(self,tag,attrs):
        if tag not in self.TAGS:raise InvalidProject("Unsupported static tag")
        a=dict(attrs)
        if len(a)!=len(attrs):raise InvalidProject("Duplicate markup attribute")
        if tag=="link":
            if a!={"rel":"stylesheet","href":"style.css"}:raise InvalidProject("Only local stylesheet link allowed")
            return
        if tag=="meta":
            if a not in ({"charset":"utf-8"},{"charset":"UTF-8"},{"name":"viewport","content":"width=device-width, initial-scale=1"},{"name":"viewport","content":"width=device-width,initial-scale=1"}):raise InvalidProject("Unsupported metadata")
            return
        for k,v in attrs:
            if k in ("id","class") and isinstance(v,str) and re.fullmatch(r"[a-zA-Z0-9 _-]{1,160}",v):continue
            if k=="lang" and isinstance(v,str) and re.fullmatch("[a-zA-Z-]{2,12}",v):continue
            if k=="aria-label" and isinstance(v,str) and len(v)<200:continue
            if tag=="button" and k=="disabled" and v in (None,"","disabled"):continue
            raise InvalidProject("Unsupported static markup attribute")
        if tag=="button" and "disabled" not in a:raise InvalidProject("Static controls must be disabled")
    def handle_endtag(self,tag):
        if tag not in self.TAGS:raise InvalidProject("Unsupported static end tag")
    def handle_startendtag(self,tag,attrs):self.handle_starttag(tag,attrs)

def validate_described_project(raw):
    p=validate_project(raw);files=p["files"]
    if files["app.js"]!=EMPTY_JS:raise InvalidProject("Executable JavaScript is not supported")
    combined="\n".join((p["title"],p["summary"],files["index.html"],files["style.css"]))
    if UNSUPPORTED.search(combined):raise InvalidProject("Unsupported service, credential or action in output")
    if re.search(r"[<>\\]|@\s*import|url\s*\(|image-set\s*\(|expression\s*\(|@\s*font-face",files["style.css"],re.I):
        raise InvalidProject("Unsupported CSS resource or escape")
    parser=StaticMarkup();parser.feed(files["index.html"]);parser.close()
    return p
