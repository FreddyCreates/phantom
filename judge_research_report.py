"""Original, deterministic research evidence brief from retained public metadata and abstract signals.
No provider calls, no model, no copied abstracts, no claims of efficacy or study quality.
"""
import base64,hashlib,re,unicodedata
from datetime import datetime,timezone
from collections import Counter
from judge_described_research import canonical_url,markdown,InvalidTopic
from paper_pdf import available as pdf_available,render_pdf
MAX_PDF=450_000
STOP=set('the and for with from this that these those into over under through using used use about their study studies analysis based results result effects effect approach journal article university international research method methods data between among across during which were been have has had are was not can may paper review evaluation assessment study evidence abstract report authors year purpose'.split())
CUES={
 'Experimental or controlled comparison':r'\b(?:randomi[sz]ed|controlled trial|control group|experiment(?:al|s)?|placebo)\b',
 'Observational or field evidence':r'\b(?:observational|cohort|cross-sectional|field study|field measurements?|survey|case study|case-control)\b',
 'Modeling or simulation':r'\b(?:simulat(?:ion|ed|ing)|model(?:ing|ling|led|ed)?|computational|numerical)\b',
 'Review or pooled synthesis':r'\b(?:systematic review|meta-analysis|scoping review|literature review)\b',
 'Comparison or baseline':r'\b(?:compar(?:e|ed|ison|ative)|baseline|reference group|versus|difference)\b',
 'Uncertainty or limitations':r'\b(?:uncertain(?:ty)?|confidence interval|limitation(?:s)?|sensitivity analysis|error margin)\b',
}
FACETS={
 'Equity and distribution':(r'\b(?:equit(?:y|able)|inequal(?:ity|ities)|unequal|disparit(?:y|ies)|redlining|underserved|distributional)\b','Which groups or areas bear the costs or receive the benefits? Check subgroup definitions and distribution of measured outcomes.'),
 'Cost and resource use':(r'\b(?:cost(?:s|-benefit)?|economic|energy demand|resource(?:s)?|efficiency|affordability|cost-effectiveness)\b','What are the resource inputs, units, assumptions and outcome denominator? Compare only like measures.'),
 'Temporal and seasonal context':(r'\b(?:season(?:al|ality)?|longitudinal|temporal|timing|follow-up|time series|daily|annual)\b','Over what period were measurements collected? Check seasonal, temporal or delayed effects before comparing records.'),
 'Spatial setting and generalizability':(r'\b(?:neighbou?rhood|city|cities|regional|urban|rural|local climate|landscape(?:s)?|geograph(?:y|ic)|hospital|campus|field site)\b','What populations, geographic settings and boundary conditions were studied? Identify limits on transferring results.'),
 'Exposure or mechanism':(r'\b(?:exposure|shade|temperature|radiation|pollut(?:ion|ant)|mechanism|dose|threshold|risk factor)\b','Which exposure or mechanism is measured, in what units, and against which reference condition?'),
 'Intervention or management':(r'\b(?:intervention|management|treatment|pruning|mitigation|targets?|planning|policy|implementation|prevention)\b','What changed, how was it implemented, and what comparison or baseline was specified?'),
 'Model assumptions and measurement':(r'\b(?:simulation|model(?:ing|ling|led|s)?|measurement(?:s)?|sensor(?:s)?|algorithm(?:s)?|prediction|regression)\b','Are outcomes observed or modeled? Check model assumptions, calibration and independent validation.'),
}
MEASURE=re.compile(r'(?i)\b(?:sample size|n)\s*[=:]\s*\d[\d,]{0,9}\b|\b\d[\d,]{0,8}\s+(?:participants?|patients?|subjects?|sites?|samples?|observations?|experiments?|trials?|years?|months?|days?)\b|\b\d{1,4}(?:\.\d{1,4})?\s*%')
def sha(data):return hashlib.sha256(data).hexdigest()
def words(value):
 return set(w for w in re.findall(r'[\w]+',value.casefold(),flags=re.UNICODE) if len(w)>=3 and not w.isnumeric() and w not in STOP and not w.startswith('_'))
def safe(value,limit):
 if not isinstance(value,str):return ''
 clean=' '.join(''.join(c if unicodedata.category(c)[0] not in ('C',) else ' ' for c in value[:limit*4]).split())
 return markdown(clean,limit)
def ids(seq):return ', '.join('['+x+']' for x in seq)
def ref_link(source):
 try:return canonical_url(source.get('url'),source.get('provider'))
 except (InvalidTopic,ValueError,TypeError):return None

def build_report(topic,evidence,source_register_sha,*,origin='Bounded scholarly-index retrieval'):
 if not isinstance(topic,str) or len(topic.encode())>400 or not isinstance(evidence,dict) or evidence.get('query')!=topic:raise ValueError('Report topic mismatch')
 if not isinstance(source_register_sha,str) or not re.fullmatch(r'[a-f0-9]{64}',source_register_sha):raise ValueError('Source register digest unavailable')
 raw=evidence.get('sources');coverage=evidence.get('coverage',[])
 if not isinstance(raw,list) or not 1<=len(raw)<=11 or not isinstance(coverage,list) or len(coverage)>12:raise ValueError('Missing bounded evidence')
 terms=words(topic);records=[];theme_sources={};method_sources={};facet_sources={}
 for i,r in enumerate(raw,1):
  if not isinstance(r,dict):raise ValueError('Malformed source')
  ident='S'+str(i);title=safe(r.get('title'),350);authors=safe(r.get('authors',''),220);year=safe(r.get('year',''),8);provider=safe(r.get('provider',''),36) or 'Index unspecified';url=ref_link(r)
  if not title or not url:raise ValueError('Unverified scholarly source')
  title_words=words(str(r.get('title',''))[:350]);abstract=r.get('abstract','');abstract=abstract[:1400] if isinstance(abstract,str) else ''
  # Basis is trustworthy only to the extent that the retrieval explicitly carried text.
  abstract_ok=bool(abstract.strip()) and r.get('basis')=='abstract';aw=words(abstract) if abstract_ok else set()
  topic_hit=sorted((title_words|aw)&terms);title_hit=sorted(title_words&terms)
  methods=[name for name,pattern in CUES.items() if abstract_ok and re.search(pattern,abstract,re.I)]
  # Isolated quantities only; not effect estimates, results, or copied passages.
  nums=[]
  if abstract_ok:
   for m in MEASURE.finditer(abstract):
    v=' '.join(m.group().split())
    if v not in nums:nums.append(v)
    if len(nums)>=3:break
  # Only original analytical counts/cues and bibliographic identifiers are retained.
  for token in (title_words|aw)-terms:
   if 3<=len(token)<=24 and token.isalpha():theme_sources.setdefault(token,set()).add(ident)
  for method in methods:method_sources.setdefault(method,[]).append(ident)
  for facet,(pattern,_) in FACETS.items():
   title_found=bool(re.search(pattern,str(r.get('title',''))[:350],re.I));abstract_found=abstract_ok and bool(re.search(pattern,abstract,re.I))
   if title_found or abstract_found:facet_sources.setdefault(facet,[]).append((ident,'abstract' if abstract_found else 'title'))
  records.append({'id':ident,'title':title,'authors':authors,'year':year,'provider':provider,'url':url,'abstract':abstract_ok,'topic_hit':topic_hit,'title_hit':title_hit,'methods':methods,'numeric':nums})
 abstr=[r for r in records if r['abstract']];meta=[r for r in records if not r['abstract']];matched=[r for r in records if r['topic_hit']];missing_terms=sorted(terms-set(x for r in records for x in r['topic_hit']));n=len(records)
 ranked=sorted(records,key=lambda r:(not r['abstract'],-len(r['topic_hit']),-len(r['title_hit']),int(r['id'][1:])))[:3]
 themes=sorted([(k,sorted(v,key=lambda x:int(x[1:]))) for k,v in theme_sources.items() if len(v)>=2],key=lambda item:(-len(item[1]),item[0]))[:6]
 observed=evidence.get('observed');observed_text=datetime.fromtimestamp(observed,timezone.utc).isoformat(timespec='seconds') if type(observed) is int and 0<observed<253402300799 else 'Not retained in this evidence packet'
 lines=['# Research brief: '+safe(topic,400),'', 'Evidence-bounded desk report | '+origin,'Observation time: '+observed_text,'', '## Findings from the retrieved evidence',f'The packet contains {n} bibliographic leads. Abstract text was available for {len(abstr)}; {len(meta)} have metadata only. {len(matched)} of {n} match at least one normalized topic term in title or available abstract. This is search relevance, not validation of a scientific claim.', 'The present material does not establish an effect size, causal result, recommendation, or consensus. Full papers, study quality and comparability were not evaluated.']
 if missing_terms:lines.append('Topic words not found in the retained titles or abstracts: '+', '.join(missing_terms)+'. These may require additional search terms or primary reading.')
 if not abstr:lines.append('No abstract or full-text content was retained. Every source below is a reading lead only; the findings cannot be synthesized from titles.')
 else:lines.append('Abstract-supported reading leads: '+ids([r['id'] for r in abstr])+'. Metadata-only leads: '+(ids([r['id'] for r in meta]) or 'none')+'. The brief reports only lexical indicators, not unverified result interpretations.')
 lines+=['','## Themes and methodological coverage','Repeated non-topic vocabulary across the retrieved title/abstract records (literal term overlap; not independent agreement):']
 if themes:
  for token,refs in themes:lines.append(f'- {token}: {len(refs)} records {ids(refs)}.')
 else:lines.append('- No additional repeated vocabulary meets the two-record threshold.')
 if abstr:
  lines.append('Method and evidence signals in the available abstracts, using disclosed literal phrase matching. Presence is not a confirmed study design; absence can reflect an abbreviated abstract.')
  for method in CUES:
   refs=method_sources.get(method,[]);lines.append(f'- {method}: '+(f'{len(refs)} '+('abstract ' if len(refs)==1 else 'abstracts ')+f'{ids(refs)}.' if refs else 'No literal cue found in retained abstracts.'))
 else:lines.append('Method coverage cannot be assessed because abstracts were not retained.')
 if facet_sources:
  lines+=['','## Research question branches','These question branches are drawn from recognizable concepts in the specific retrieved records. Citations identify the lead, not proof of its answer.']
  for facet,refs in sorted(facet_sources.items(),key=lambda item:(-len(item[1]),item[0])):
   title=[i for i,basis in refs if basis=='title'];abstract_ids=[i for i,basis in refs if basis=='abstract'];basis=[]
   if abstract_ids:basis.append('abstract cues '+ids(abstract_ids))
   if title:basis.append('title cues '+ids(title))
   lines.append('- '+facet+' ('+'; '.join(basis)+'): '+FACETS[facet][1])
 lines+=['','## Priority reading and decisions to verify','Read these sources first: abstract availability takes precedence, then topic-term overlap in title/abstract and title alone. This is a transparent reading order, not a quality or citation ranking.']
 for r in ranked:
  lines.append(f"- [{r['id']}] {r['title']} ({r['year'] or 'year unavailable'}): {'abstract available' if r['abstract'] else 'metadata only'}; {len(r['topic_hit'])}/{len(terms)} topic terms matched. "+('Verify design, setting, comparator, outcome definition and uncertainty in the paper.' if r['abstract'] else 'Obtain the actual abstract and primary text before drawing conclusions.'))
 lines+=['','## Evidence ledger','Each item retains its primary identifier below. Abstract text is not reproduced or stored in this report; methodological cue labels and isolated quantitative mentions are extraction signals, not study results.']
 for r in records:
  lines.append(f"### [{r['id']}] {r['title']}")
  lines.append(f"{r['authors'] or 'Authors unavailable'} ({r['year'] or 'year unavailable'}). {r['provider']}. "+('Abstract available in retrieved evidence.' if r['abstract'] else 'Bibliographic metadata only.'))
  lines.append('Topic alignment: '+(', '.join(r['topic_hit']) or 'No exact normalized term match')+'.')
  if r['abstract']:
   lines.append('Method/coverage cues: '+('; '.join(r['methods']) or 'None detected by the listed phrase patterns')+'.')
   lines.append('Isolated quantitative mentions: '+('; '.join(r['numeric']) or 'None extracted')+'. No outcome, denominator or causal meaning assigned.')
  lines.append('Source: '+r['url'])
 lines+=['','## Limits and verification plan','- Obtain the full papers for the priority leads; extract populations/settings, comparators, outcome definitions, measured effect estimates and reported uncertainties into separate source-level rows.','- Do not pool or compare numeric mentions unless the measured quantity, units, denominator and design agree. Record contrary and null findings instead of selecting favorable results.']
 if meta:lines.append('- Resolve metadata-only leads '+ids([r['id'] for r in meta])+ ' with primary texts; exclude any source that fails the research question rather than guessing its results.')
 if abstr and not method_sources.get('Uncertainty or limitations'):lines.append('- No uncertainty/limitations cue was found in the retained abstracts. Obtain confidence intervals, error models or limitations directly from the papers before interpreting magnitudes.')
 if missing_terms:lines.append('- Review the search for missing topic vocabulary and report a revised query separately rather than silently changing this receipt.')
 lines+=['','## Retrieval provenance']
 for item in coverage:
  if not isinstance(item,dict):continue
  provider=safe(item.get('provider'),100);status=safe(item.get('status'),100);count=item.get('count');
  if provider and status and type(count) is int and 0<=count<=10000:lines.append(f'- {provider}: {status}; index returned {count} candidate records before filtering.')
 if not coverage:lines.append('- Index-level response counts and statuses were not retained with this evidence packet.')
 lines+=['- Source register SHA-256: '+source_register_sha,'- Method: deterministic evidence map v1. Topic vocabulary and frequency counts come only from the bounded retained titles/abstracts; phrase matching on abstract text gives cues, not facts. No model was called; no new source was fetched; no outcome data or experiments were generated.']
 text='\n'.join(lines)+'\n';raw_md=text.encode()
 if len(raw_md)>48_000:raise ValueError('Report exceeds bound')
 return {'format':'phantom-evidence-report/v1','title':'Research brief: '+safe(topic,400),'markdown':text,'sha256':sha(raw_md),'source_register_sha256':source_register_sha,'source_count':n,'abstract_count':len(abstr),'metadata_count':len(meta),'source_ids':[r['id'] for r in records],'pdf_status':'unavailable','pdf_sha256':None,'pdf_bytes':None}

def with_pdf(report):
 # Render once; persist exact returned bytes, not a dynamically regenerated PDF.
 if not pdf_available():return report
 try:
  # The existing Helvetica renderer cannot guarantee non-Latin glyphs; keep
  # full Markdown when the supported PDF glyph range is uncertain.
  text=report['markdown']
  if any(ord(c)>255 and c not in '\u2013\u2014\u2018\u2019\u201c\u201d\u2022\u2026' for c in text):return report
  encoded=render_pdf(text,'phantom-research-report.md')
  if not encoded.startswith(b'%PDF-') or len(encoded)>MAX_PDF:return report
  return {**report,'pdf_status':'ready','pdf_sha256':sha(encoded),'pdf_bytes':len(encoded),'pdf_base64':base64.b64encode(encoded).decode('ascii')}
 except Exception:return report

def artifact_bytes(report,kind):
 if not isinstance(report,dict) or report.get('format')!='phantom-evidence-report/v1':raise ValueError('No saved research brief')
 md=report.get('markdown')
 if not isinstance(md,str) or len(md.encode())>48000 or sha(md.encode())!=report.get('sha256'):raise ValueError('Saved Markdown mismatch')
 if kind=='md':return md.encode()
 if kind!='pdf' or report.get('pdf_status')!='ready':raise ValueError('Saved PDF unavailable')
 b64=report.get('pdf_base64')
 if not isinstance(b64,str) or len(b64)>4*((MAX_PDF+2)//3):raise ValueError('Invalid saved PDF')
 payload=base64.b64decode(b64,validate=True)
 if not payload.startswith(b'%PDF-') or len(payload)!=report.get('pdf_bytes') or sha(payload)!=report.get('pdf_sha256'):raise ValueError('Saved PDF mismatch')
 return payload
