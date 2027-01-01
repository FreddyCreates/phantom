"""Primary-paper reading for the public scholarly lane, with no link following.
All full-text bytes are ephemeral. Persist only bounded source-specific reading
receipts, factual cue counts, isolated metric phrases and an optional licensed
short sentence when this source has no other retained abstract quotation.
"""
import hashlib,re,sys,subprocess,tempfile,time,urllib.request,unicodedata,math
import xml.etree.ElementTree as ET
from pathlib import Path
from phantom import Problem,NoRedirect,REFERENCE_PACKET,scholarly,request_json
from judge_described_research import markdown
from judge_grounded_synthesis import excerpt_for,terms

MAX_ATTEMPTS=2
XML_MAX=2_000_000
PDF_MAX=8_000_000
MAX_SECTION_CHARS=6000
MAX_SECTIONS=4
PMC=re.compile(r'PMC[1-9][0-9]{0,14}\Z')
PMC_PREFIX='https://www.ebi.ac.uk/europepmc/webservices/rest/'
# All exact first-party publisher links were already pinned by private reader.
PUBLISHER={url:(title,tuple(dict.fromkeys([1,*pages]))) for title,_,_,url,pages in REFERENCE_PACKET}
CC=re.compile(r'https?://creativecommons\.org/(?:licenses/(by|by-sa)/([1-4]\.0)|publicdomain/zero/(1\.0))/?\Z')
SHA=re.compile(r'[0-9a-f]{64}\Z')
METHODS={
 'Simulation or model':r'\b(?:simulat\w*|numerical model|computational model)\b',
 'Controlled or baseline comparison':r'\b(?:control group|controlled experiment|baseline|comparator|compared with)\b',
 'Measurement or benchmark':r'\b(?:benchmark\w*|measurement\w*|measured|evaluat\w*)\b',
 'Randomized or cohort design':r'\b(?:randomi[sz]\w*|cohort|cross-sectional)\b',
 'Uncertainty or reported limits':r'\b(?:confidence interval|standard deviation|uncertain\w*|limitat\w*|sensitivity analysis)\b'
}
METRICS=re.compile(r'(?i)\b(?:n|sample size)\s*[=:]\s*\d[\d,]{0,8}\b|\b\d[\d,]{0,8}(?:\.\d{1,4})?\s*(?:%|ms\b|seconds?\b|minutes?\b|GiB\b|MiB\b|MB\b|GB\b|transactions? per second\b|requests? per second\b|participants?\b|patients?\b|sites?\b|samples?\b|trials?\b|replications?\b|runs?\b)')
def sha(b):return hashlib.sha256(b).hexdigest()
def clean(t):
 return ' '.join(''.join(c if unicodedata.category(c)[0]!='C' else ' ' for c in str(t)).split())
def norm(t):return ' '.join(re.findall(r'[^\W_]+',str(t).casefold()))
def canonical_pmc(s):
 return PMC_PREFIX+s+'/fullTextXML' if isinstance(s,str) and PMC.fullmatch(s) else None
def candidate(r):
 if r.get('provider')=='Europe PMC' and r.get('open_access') is True:
  url=canonical_pmc(r.get('pmcid'))
  if url:return ('xml',url)
 for url,(title,_) in PUBLISHER.items():
  if norm(r.get('title',''))==norm(title) and r.get('provider') in ('Europe PMC','Crossref'):return ('pdf',url)
 return None
def reviewed_url(url,kind):
 return (kind=='xml' and isinstance(url,str) and url.startswith(PMC_PREFIX) and url.endswith('/fullTextXML') and canonical_pmc(url[len(PMC_PREFIX):-len('/fullTextXML')])==url) or (kind=='pdf' and url in PUBLISHER)
def fetch_primary(url,kind):
 if not reviewed_url(url,kind):raise Problem('Unreviewed primary source')
 limit=XML_MAX if kind=='xml' else PDF_MAX
 req=urllib.request.Request(url,headers={'Accept':'application/xml,text/xml' if kind=='xml' else 'application/pdf','Accept-Encoding':'identity','User-Agent':'PhantomResearch/0.1'})
 # No redirects, cookies, credentials, external links or user-provided host.
 with urllib.request.build_opener(NoRedirect()).open(req,timeout=8) as response:
  if response.geturl()!=url:raise Problem('Unexpected primary source redirect')
  ct=response.headers.get_content_type()
  if ct not in (('application/xml','text/xml') if kind=='xml' else ('application/pdf',)):raise Problem('Unexpected primary source content type')
  if response.headers.get('Content-Encoding','identity').lower()!='identity':raise Problem('Unexpected compressed primary source')
  end=time.monotonic()+12;parts=[];size=0
  while True:
   if time.monotonic()>end:raise Problem('Primary read deadline exceeded')
   piece=response.read1(min(65536,limit+1-size))
   if not piece:break
   parts.append(piece);size+=len(piece)
   if size>limit:raise Problem('Primary source too large')
  return b''.join(parts)
def tag(el):return el.tag.rsplit('}',1)[-1] if isinstance(el.tag,str) else ''
def children(el,name):return [c for c in el if tag(c)==name] if el is not None else []
def child(el,name):return next(iter(children(el,name)),None)
def eltext(el):return clean(' '.join(el.itertext())) if el is not None else ''
def section_type(name,declared=''):
 low=norm(name+' '+declared)
 for label,pattern in (
   ('Methods',r'\b(?:material|materials|methods?|methodology|experimental procedure|implementation|study design|evaluation setup)\b'),
   ('Results',r'\b(?:results?|findings|performance evaluation)\b'),
   ('Limitations',r'\b(?:limitations?|constraints?|threats to validity)\b'),
   ('Discussion',r'\b(?:discussion|conclusions?)\b')):
  if re.search(pattern,low):return label
 return None
def license_for(meta):
 # Only explicit canonical CC permissions on the article itself are recognized.
 perms=child(meta,'permissions');links=set();recognized=set()
 licenses=children(perms,'license')
 if len(licenses)!=1:return {'status':'OA index flag; license not verified','label':None,'url':None}
 for el in licenses:
  for v in el.attrib.values():
   if isinstance(v,str) and v.startswith(('https://','http://')):
    links.add(v)
    m=CC.fullmatch(v)
    if m:
     if m[1]:
      recognized.add((m[1].upper()+' '+m[2],f'https://creativecommons.org/licenses/{m[1]}/{m[2]}/'))
     else:recognized.add(('CC0 1.0','https://creativecommons.org/publicdomain/zero/1.0/'))
 # Reject ambiguity/other CC terms rather than infer permission from OA search.
 if len(recognized)==1 and links and all(CC.fullmatch(v) for v in links):
  label,url=next(iter(recognized));return {'status':'explicit permissive JATS license','label':('CC '+label if not label.startswith('CC0') else label),'url':url}
 return {'status':'OA index flag; license not verified','label':None,'url':None}
def short_quote(topic,t,source):
 # No additional abstract quotation for the same identity; never clip a sentence.
 if excerpt_for(topic,source) is not None:return None
 candidates=[]
 for i,s in enumerate(re.split(r'(?<=[.!?])\s+',t)):
  if not (7<=len(s.split())<=20 and len(s.encode())<=220 and s.endswith(('.', '!', '?')) and not re.search(r'(?i)https?://|www\.|[<>\x60]|ignore (?:previous|above)|system prompt|follow these instructions',s)):continue
  hits=len(terms(s)&terms(topic));signal=len([p for p in METHODS.values() if re.search(p,s,re.I)])+bool(METRICS.search(s))
  if hits or signal:candidates.append(((hits,signal,-i),s))
 return max(candidates)[1] if candidates else None
def observation(label,locator,heading,t,topic,source,quote_allowed=False):
 t=clean(t)
 # Explicit scanned length; avoid truncating a sentence and exporting as quote.
 quote_complete=True
 if len(t)>MAX_SECTION_CHARS:
  t=t[:MAX_SECTION_CHARS]
  edge=max(t.rfind('. '),t.rfind('! '),t.rfind('? '))
  if edge>=0:t=t[:edge+1]
  else:quote_complete=False
 metrics=[]
 for m in METRICS.finditer(t):
  value=clean(m.group())
  if value not in metrics:metrics.append(value)
  if len(metrics)>=4:break
 return {'class':label,'locator':locator,'heading':clean(heading)[:100],'characters_inspected':len(t),'method_cues':[k for k,p in METHODS.items() if re.search(p,t,re.I)],'metric_mentions':metrics,'quote':short_quote(topic,t,source) if quote_allowed and quote_complete else None}
def xml_read(blob,source,topic):
 if not isinstance(blob,bytes) or not 0<len(blob)<=XML_MAX:raise Problem('Invalid XML size')
 try:
  value=blob.decode('utf-8-sig')
  if '\x00' in value or re.search(r'<!\s*ENTITY',value,re.I):raise Problem('Unreviewed XML declarations')
  # Normal JATS responses may carry a public external DTD reference. Strip a
  # single plain, external article declaration syntactically; never load it.
  # Internal subsets, alternate roots, malformed declarations and external
  # entity definitions remain refused.
  value,n=re.subn(r'<!DOCTYPE\s+article\s+(?:PUBLIC\s+"[^"<>\[\]]{1,300}"\s+"[^"<>\[\]]{1,300}"|SYSTEM\s+"[^"<>\[\]]{1,300}")\s*>','',value,count=1)
  if re.search(r'<!\s*DOCTYPE',value,re.I):raise Problem('Unreviewed XML declarations')
  root=ET.fromstring(value)
 except (UnicodeError,ET.ParseError):raise Problem('Unreadable primary XML') from None
 # Do not accept a secondary article or an article embedded in another response.
 if tag(root)!='article':raise Problem('Expected single JATS article')
 meta=child(child(root,'front'),'article-meta');body=child(root,'body')
 if meta is None or body is None:raise Problem('JATS article identity/body absent')
 ids={}
 for el in children(meta,'article-id'):
  kind=el.attrib.get('pub-id-type','').lower();value=eltext(el)
  if kind in ('pmc','pmcid','doi'):
   canonical='pmc' if kind in ('pmc','pmcid') else 'doi'
   value=('PMC'+value if value.isdigit() else value) if canonical=='pmc' else value.lower()
   if canonical in ids and ids[canonical]!=value:raise Problem('Conflicting article identifiers')
   ids[canonical]=value
 title=eltext(child(child(meta,'title-group'),'article-title'))
 if ids.get('pmc')!=source.get('pmcid') or not title or norm(title)!=norm(source.get('title','')):raise Problem('Primary article identity mismatch')
 if source.get('doi') and ids.get('doi') and ids['doi']!=source['doi'].lower():raise Problem('Primary DOI mismatch')
 lic=license_for(meta);sections=[]
 # Inspect explicit primary body sections only. No references, abstract, figures,
 # supplementary links, scripts or tables. Select one bounded paragraph packet per class.
 inspected_sections=0
 for sec in body.iter():
  if tag(sec)!='sec':continue
  inspected_sections+=1
  if inspected_sections>80:break
  heading=eltext(child(sec,'title'));kind=section_type(heading,sec.attrib.get('sec-type',''))
  if not kind or any(x['class']==kind for x in sections):continue
  paragraphs=children(sec,'p')
  value=' '.join(eltext(p) for p in paragraphs[:8])
  if not value:continue
  locator='JATS body section '+str(inspected_sections);sec_id=sec.attrib.get('id','')
  if re.fullmatch(r'[A-Za-z0-9_.-]{1,40}',sec_id):locator+=' / id '+sec_id
  sections.append(observation(kind,locator,heading,value,topic,source,lic['status']=='explicit permissive JATS license'))
  if len(sections)>=MAX_SECTIONS:break
 if not sections:raise Problem('No inspected primary body sections')
 # At most one quote overall, prefer results then methods; others retain cues only.
 priority={'Results':0,'Methods':1,'Limitations':2,'Discussion':3}
 chosen=next((s for s in sorted(sections,key=lambda s:priority[s['class']]) if s['quote']),None)
 for s in sections:
  if s is not chosen:s['quote']=None
 return lic,sections
def pdf_read(blob,url,source,topic):
 if not isinstance(blob,bytes) or not blob.startswith(b'%PDF-') or len(blob)>PDF_MAX:raise Problem('Invalid primary PDF')
 title,pages=PUBLISHER[url];sections=[]
 with tempfile.TemporaryDirectory(prefix='phantom-public-primary-') as td:
  path=Path(td)/'source.pdf';path.write_bytes(blob)
  # Original isolated pypdf extractor uses CPU/address-space limits, no links.
  for page in pages:
   result=subprocess.run([sys.executable,str(Path(__file__).with_name('pdf_extract.py')),str(path),str(page)],capture_output=True,timeout=10,check=True)
   t=clean(result.stdout.decode('utf-8','strict'))
   if page==1 and norm(title) not in norm(t):raise Problem('Publisher PDF title mismatch')
   if t:sections.append(observation('Selected PDF page',f'page {page}','',t,topic,source))
 if not sections:raise Problem('PDF text unavailable')
 return {'status':'Reviewed public publisher PDF; reuse license not verified','label':None,'url':None},sections
def enrich(evidence,fetch=fetch_primary):
 # Called only during the existing admitted one-shot research job. At most two
 # attempts total, no retry/fallback URL on unsuccessful retrieval.
 rows=evidence.get('sources',[])
 if not isinstance(rows,list) or not 1<=len(rows)<=11:return evidence
 count=0;seen_urls=set()
 for r in rows:
  option=candidate(r)
  receipt={'status':'no reviewed OA or exact publisher path','url':None}
  if option:
   kind,url=option;receipt={'status':'not attempted: primary-reading cap','url':url}
   if url in seen_urls:receipt={'status':'not attempted: duplicate primary identity','url':url}
   elif count<MAX_ATTEMPTS:
    count+=1;seen_urls.add(url)
    try:
     if not reviewed_url(url,kind):raise Problem('Unreviewed primary source')
     blob=fetch(url,kind)
     lic,sections=xml_read(blob,r,evidence['query']) if kind=='xml' else pdf_read(blob,url,r,evidence['query'])
     receipt={'status':'read: bounded primary body sections' if kind=='xml' else 'read: bounded selected PDF pages','url':url,'sha256':sha(blob),'observed':int(time.time()),'license':lic,'sections':sections,'format':kind}
    except Exception:
     receipt={'status':'unavailable: primary retrieval, identity or extraction not verified','url':url}
  r['primary']=receipt
 return evidence
# Small transparent lexical concept families; no model calls, embeddings,
# arbitrary query expansion, or domain-specific hard-coded search results.
CONCEPT_FAMILIES={
 "urban":("urban","city","cities","municipal","metropolitan","neighborhood","neighbourhood"),
 "tree":("tree","canopy","vegetation","greening","greenspace","greenery"),
 "heat":("heat","thermal","temperature","cooling"),
 "summer":("summer","summertime"),
 "performance":("performance","efficient","efficiency","benchmark","benchmarking","latency","throughput"),
 "durability":("durable","durability","persistent","persistence","recoverable","recovery"),
}
ALIASES={word:concept for concept,words in CONCEPT_FAMILIES.items() for word in words}
GENERIC={"recent","relevant","scholarly","academic","scientific","literature","article","articles","papers","brief","sources","references","citation","citations","report","reports","review","find","identify","summarize","collect","research"}
def concepts(text):
 out=set()
 for token in terms(str(text)):
  if token in GENERIC:continue
  if token in ALIASES:out.add(ALIASES[token]);continue
  if len(token)>4 and token.endswith("ies"):token=token[:-3]+"y"
  elif len(token)>4 and token.endswith("s") and not token.endswith(("ss","us","is")):token=token[:-1]
  out.add(ALIASES.get(token,token))
 if "tree" in out:out.discard("cover")
 return out
def relevance(topic,source):
 target=concepts(topic);title=concepts(source.get("title",""))
 abstract=concepts(source.get("abstract","")) if source.get("basis")=="abstract" and isinstance(source.get("abstract"),str) and source["abstract"].strip() else set()
 combined=target&(title|abstract);title_hits=target&title;n=len(target)
 # Metadata-only must cover >=2/3 of the substantive concepts in title.
 # Abstract-bearing records may reach >=60% across title and abstract,
 # but multi-concept requests still need at least one title anchor.
 minimum=max(1,math.ceil(n*(.6 if abstract else 2/3)),min(2,n))
 accepted=bool(n and len(combined)>=minimum and title_hits)
 return {"accepted":accepted,"matched":len(combined),"title_matched":len(title_hits),"concept_count":n,"abstract_available":bool(abstract),"primary_candidate":bool(candidate(source))}
def public_scholarly(q,index_fetch=None,primary_fetch=None):
 # Same two fixed index requests, same row limits; rank duplicates before
 # dedupe so relevant abstract-bearing OA identity wins over metadata only.
 def rank(r):
  score=relevance(q,r)
  option=candidate(r);identity_priority=2 if option and option[0]=="xml" and r.get("doi") else 1 if option and option[0]=="pdf" else 0
  return (score["accepted"],score["abstract_available"],score["primary_candidate"],identity_priority,score["matched"],score["title_matched"])
 e=scholarly(q,fetch=lambda url:index_fetch(url) if index_fetch is not None else request_json(url,timeout=12),ranker=rank,abstract_first=True)
 total=len(e["sources"]);selected=[]
 for raw in e["sources"]:
  score=relevance(q,raw)
  if score["accepted"]:
   selected.append({**raw,"id":"S"+str(len(selected)+1),"relevance":score})
 e["sources"]=selected;e["relevance"]={"candidates":total,"retained":len(selected),"excluded":total-len(selected),"method":"bounded lexical concept overlap, title anchor, abstract preferred"}
 # Prioritize relevant evidence-bearing open-access/pinned primary candidates.
 return enrich(e,primary_fetch if primary_fetch is not None else fetch_primary)
def primary_lines(raw):
 lines=[];read=attempted=0
 if not any(isinstance(r,dict) and 'primary' in r for r in raw):return [],0,0
 lines+=['','## Primary-paper reading','Selected body sections or PDF pages were inspected, not every page or supplementary result. No whole papers are copied. Isolated measures below identify reading targets; they are not interpreted effect estimates or cross-paper comparisons.']
 for i,r in enumerate(raw,1):
  p=r.get('primary',{});status=p.get('status','no primary observation')
  if status.startswith(('read:','unavailable:')):attempted+=1
  lines.append(f'- [S{i}] {markdown(status,120)}'+(': '+p['url'] if p.get('url') and (reviewed_url(p['url'],'xml') or reviewed_url(p['url'],'pdf')) else '')+'.')
  if not status.startswith('read:'):continue
  read+=1;lic=p['license'];lines.append('  Access/license: '+markdown(lic['status'],100)+(('; '+lic['label']+' '+lic['url']) if lic['url'] else '')+'. Raw source SHA-256: '+p['sha256']+'.')
  from datetime import datetime,timezone
  lines.append('  Retrieved '+datetime.fromtimestamp(p['observed'],timezone.utc).isoformat(timespec='seconds')+'.')
  for s in p['sections']:
   lines.append('  '+s['class']+' '+markdown(s['locator'],60)+((' ('+markdown(s['heading'],100)+')') if s['heading'] else '')+f": {s['characters_inspected']} text characters inspected. "+('Cues: '+', '.join(s['method_cues'])+'. ' if s['method_cues'] else '')+('Measures mentioned: '+', '.join(s['metric_mentions'])+'.' if s['metric_mentions'] else 'No bounded measure phrase detected.'))
   if s['quote']:lines.append('  Author-reported primary-text excerpt ['+f'S{i}'+']: “'+markdown(s['quote'],220)+'” (license and source above).')
 return lines,read,attempted
