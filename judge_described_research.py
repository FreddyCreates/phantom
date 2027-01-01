"""Literal public scholarly topic and bounded source register. No arbitrary URLs."""
import hashlib,re,unicodedata
from urllib.parse import urlsplit,unquote

MAX_TOPIC_BYTES=400
class InvalidTopic(ValueError):pass

def topic_text(value):
    if not isinstance(value,str) or not value.strip() or len(value.encode())>MAX_TOPIC_BYTES:
        raise InvalidTopic("Enter a short public scholarly topic, up to 400 UTF-8 bytes.")
    # Keep query literal; no URLs, email, field selectors, wildcard or syntax.
    if any(not (unicodedata.category(c)[0] in ("L","N","M") or c in " ,.-'’") for c in value):
        raise InvalidTopic("Use ordinary topic words only, without URLs, private details or query operators.")
    if not any(unicodedata.category(c)[0]=="L" for c in value):
        raise InvalidTopic("Enter a public scholarly topic.")
    if re.search(r"(?i)\b(?:https?|api[ -]?key|private[ -]?key|password|secret token|login credential|(?:sk|pk)[_-][a-z0-9]{12,})\b",value) or re.search(r"\b(?:AND|OR|NOT)\b",value) or re.search(r"(?i)\b[a-z0-9-]+\.(?:com|org|net|io|dev|app|edu|gov)\b",value):
        raise InvalidTopic("Do not include URLs or credentials.")
    return value.strip()

def clean_proposed_topic(value):
    # Remove only obvious request/deliverable boilerplate from a model proposal;
    # never silently remove a substantive user constraint, or widen a query.
    value=topic_text(value)
    value=re.sub(r"(?i)^\s*(?:(?:find|identify|review|summarize|collect)\s+)?(?:(?:recent|relevant|current|published)\s+)?(?:(?:peer-reviewed|scholarly|academic|scientific)\s+)?(?:literature|studies|research papers|research|articles|papers|evidence)\s+(?:about|on|concerning|regarding)\s+","",value,count=1)
    value=re.sub(r"(?i)[, ]+with\s+(?:a\s+)?(?:research\s+brief|report|literature review|summary)\s+(?:and|with)\s+(?:sources|references|citations)\s*\.?$","",value,count=1)
    return topic_text(value.strip(" ,."))

def markdown(value,limit):
    # Retrieved text is data. Avoid active Markdown links, images and HTML.
    if not isinstance(value,str):raise InvalidTopic("Invalid source field")
    return re.sub(r"([\\`*_{}\[\]<>!|#])",r"\\\1"," ".join(value.split())[:limit])

def canonical_url(raw,provider):
    if not isinstance(raw,str) or len(raw)>700 or any(c.isspace() or c in "<>\\" for c in raw):raise InvalidTopic("Invalid source link")
    u=urlsplit(raw)
    if u.scheme!="https" or u.username or u.password or u.port is not None or u.query or u.fragment:
        raise InvalidTopic("Invalid source link")
    if provider=="Crossref" and u.netloc=="doi.org" and re.fullmatch(r"/10\.\d{4,9}/[^\s<>]{1,180}",unquote(u.path)):return raw
    if provider=="Europe PMC" and u.netloc=="europepmc.org" and re.fullmatch(r"/article/(MED|PMC|PPR|AGR|CBA|CTX|ETH|HIR|PAT)/[A-Za-z0-9.\-]+",u.path):return raw
    raise InvalidTopic("Unreviewed source link")

def source_register(topic,evidence):
    if not isinstance(evidence,dict) or evidence.get("query")!=topic:raise InvalidTopic("Result topic mismatch")
    observed=evidence.get("observed")
    if type(observed) is not int or not 0<observed<2**53:raise InvalidTopic("Invalid observation time")
    sources=evidence.get("sources");coverage=evidence.get("coverage")
    if not isinstance(sources,list) or not 1<=len(sources)<=11 or not isinstance(coverage,list) or len(coverage)!=2:
        raise InvalidTopic("Missing bounded scholarly evidence")
    providers={"Crossref","Europe PMC"};valid_coverage=[]
    for row in coverage:
        if not isinstance(row,dict) or row.get("provider") not in providers or row.get("status") not in ("retrieved","unavailable") or type(row.get("count")) is not int or not 0<=row["count"]<=10000:
            raise InvalidTopic("Invalid source coverage")
        valid_coverage.append({k:row[k] for k in ("provider","status","count")})
    if {r["provider"] for r in valid_coverage}!=providers:raise InvalidTopic("Incomplete source coverage")
    retrieved={r["provider"] for r in valid_coverage if r["status"]=="retrieved"}
    lines=[]
    for i,r in enumerate(sources,1):
        if not isinstance(r,dict) or r.get("provider") not in retrieved:raise InvalidTopic("Unreviewed source provider")
        url=canonical_url(r.get("url"),r["provider"]); title=markdown(r.get("title"),350)
        if not title:raise InvalidTopic("Empty source title")
        authors=markdown(r.get("authors",""),220);year=markdown(r.get("year",""),8)
        # No abstracts/full-text passages in the exported source register.
        lines.append(f"- [S{i}] {title} — {authors} ({year}). {r['provider']}, bibliographic metadata; <{url}>")
    content="# Research source register\n\nTopic: "+markdown(topic,400)+"\n\n"+"\n".join(lines)+"\n\nBibliographic discovery, not a full-text review or experimental result. These are retrieved leads, not independently confirmed claims."
    relevance=evidence.get("relevance")
    if isinstance(relevance,dict):content+="\n\nRelevance screening: "+str(relevance["retained"])+" retained of "+str(relevance["candidates"])+" unique indexed candidates. "+str(relevance["excluded"])+" excluded for insufficient concept overlap. Lexical screening is not a study-quality assessment."
    return {"title":"Live source register","topic":topic,"content":content,"sha256":hashlib.sha256(content.encode()).hexdigest(),"coverage":valid_coverage,"count":len(lines),"observed":observed}
