"""Offline fixtures exercise original index parser, exact primary reads, real
pypdf subprocess, public research HTTP/SQLite/exports and fail-closed coverage."""
import hashlib,json,tempfile,threading,time,unittest,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch
from io import BytesIO
from reportlab.pdfgen import canvas
from judge import Demo,server
from judge_primary_evidence import *
from judge_described_research import source_register
from judge_research_report import build_report,with_pdf,artifact_bytes

TOPIC='Durable workflows performance benchmark'
TITLE='Workflow performance benchmark and reliability'
PDFURL=next(iter(PUBLISHER))
PDFTITLE=PUBLISHER[PDFURL][0]
PMCID='PMC1234567'
XMLURL=canonical_pmc(PMCID)
PRIVATE='PRIVATE BODY SENTINEL NEVER EXPORTED'
def xml_fixture(title=TITLE,id=PMCID,doi='10.1234/primary',license='https://creativecommons.org/licenses/by/4.0/'):
 # Artificial primary fixture, not a real paper or experimental result.
 return f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE article PUBLIC "-//NLM//DTD JATS Article//EN" "JATS-archivearticle1.dtd">
<article xmlns:xlink="http://www.w3.org/1999/xlink"><front><article-meta>
<article-id pub-id-type="pmc">{id[3:]}</article-id><article-id pub-id-type="doi">{doi}</article-id><title-group><article-title>{title}</article-title></title-group>
<permissions><license xlink:href="{license}"/></permissions></article-meta></front><body>
<sec sec-type="methods"><title>Methods</title><p>We benchmarked the workflow under 12 trials using the same baseline hardware. {PRIVATE}.</p></sec>
<sec><title>Results</title><p>The workflow completed benchmark requests in 18 ms across the synthetic comparison. The remaining fixture text is not an experiment.</p></sec>
<sec><title>Limitations</title><p>Limitations include a small simulated workload. Measurement uncertainty was not estimated.</p></sec>
</body><back><ref-list>{PRIVATE}</ref-list></back></article>'''.encode()
def fake_pdf(title=PDFTITLE):
 b=BytesIO();c=canvas.Canvas(b)
 for i in range(1,6):
  c.drawString(40,780,title if i==1 else 'Synthetic page '+str(i))
  c.drawString(40,750,'The benchmark observes 25 requests per second across 10 runs.')
  c.drawString(40,720,PRIVATE);c.showPage()
 c.save();return b.getvalue()
def index(url,abstract=''):
 if url.startswith('https://api.crossref.org/'):
  return {'message':{'items':[{'DOI':'10.1234/reviewed','title':[PDFTITLE],'author':[{'family':'Synthetic'}],'published':{'date-parts':[[2022]]}},{'DOI':'10.1234/meta','title':['Workflow performance benchmark metadata lead'],'author':[],'published':{'date-parts':[[2025]]}}]}}
 if url.startswith(PMC_PREFIX+'search?'):
  return {'resultList':{'result':[{'id':'112233','source':'MED','title':TITLE,'doi':'10.1234/primary','pmcid':PMCID,'isOpenAccess':'Y','pubYear':'2026','authorString':'Synthetic Fixture','abstractText':abstract},{'id':'8844','source':'MED','title':'Workflow performance benchmark additional paper','pmcid':'PMC999999','isOpenAccess':'Y','pubYear':'2026'},{'id':'6688','source':'MED','title':'Workflow performance benchmark unavailable paper','pmcid':'PMC777777','isOpenAccess':'N','pubYear':'2026'}]}}
 raise AssertionError(url)

class Primary(unittest.TestCase):
 def test_exact_identity_licenses_and_no_full_text(self):
  s={'title':TITLE,'pmcid':PMCID,'doi':'10.1234/primary','basis':'bibliographic metadata'}
  lic,sections=xml_read(xml_fixture(),s,TOPIC)
  self.assertEqual(lic['label'],'CC BY 4.0');self.assertEqual([x['class'] for x in sections],['Methods','Results','Limitations'])
  self.assertIn('18 ms',sections[1]['metric_mentions']);self.assertIn('12 trials',sections[0]['metric_mentions'])
  self.assertEqual(sum(bool(x['quote']) for x in sections),1);self.assertNotIn(PRIVATE,json.dumps(sections))
  for bad in (xml_fixture(id='PMC1111111'),xml_fixture(title='Unrelated title'),xml_fixture(doi='10.1234/wrong'),b'<!DOCTYPE article [<!ENTITY x SYSTEM "file:///etc/passwd">]><article>&x;</article>',b'\x00'+xml_fixture(),b'<article/>',b'x'*(XML_MAX+1)):
   with self.assertRaises(Problem):xml_read(bad,s,TOPIC)
  lic,sections=xml_read(xml_fixture(license='https://creativecommons.org/licenses/by-nc/4.0/'),s,TOPIC)
  self.assertIsNone(lic['label']);self.assertFalse(any(x['quote'] for x in sections))
  s['basis']='abstract';s['abstract']='We evaluated the workflow performance benchmark with an established baseline. This is a second abstract sentence.'
  self.assertIsNotNone(excerpt_for(TOPIC,s));lic,sections=xml_read(xml_fixture(),s,TOPIC)
  self.assertFalse(any(x['quote'] for x in sections))
 def test_real_pdf_resource_bounded_extractor(self):
  s={'title':PDFTITLE}
  lic,pages=pdf_read(fake_pdf(),PDFURL,s,TOPIC)
  self.assertIsNone(lic['label']);self.assertEqual([p['locator'] for p in pages],['page 1','page 5']);self.assertIn('25 requests per second',pages[1]['metric_mentions'])
  self.assertFalse(any(x['quote'] for x in pages));self.assertNotIn(PRIVATE,json.dumps(pages))
  with self.assertRaises(Problem):pdf_read(fake_pdf('Different paper'),PDFURL,s,TOPIC)
  with self.assertRaises(Problem):pdf_read(b'<html/>',PDFURL,s,TOPIC)
  for url in ('https://example.org/fetch','https://www.ebi.ac.uk/europepmc/webservices/rest/PMC1/../fullTextXML',XMLURL+'?secret=x','http://www.ebi.ac.uk/europepmc/webservices/rest/PMC1234567/fullTextXML'):
   for kind in ('xml','pdf'):self.assertFalse(reviewed_url(url,kind))
 def test_default_transport_only_exact_https_no_redirect_or_auth(self):
  from email.message import Message
  class Response:
   def __init__(self,raw,url=XMLURL,ct='application/xml'):
    self.data=BytesIO(raw);self.url=url;self.headers=Message();self.headers['Content-Type']=ct
   def __enter__(self):return self
   def __exit__(self,*_):return False
   def geturl(self):return self.url
   def read1(self,n):return self.data.read(n)
  class Opener:
   def __init__(self,response):self.response=response;self.seen=[]
   def open(self,req,timeout):
    self.seen.append(req);self.asserted_timeout=timeout;return self.response
  o=Opener(Response(xml_fixture()))
  with patch('judge_primary_evidence.urllib.request.build_opener',return_value=o) as build:
   self.assertEqual(fetch_primary(XMLURL,'xml'),xml_fixture())
   self.assertIsInstance(build.call_args.args[0],NoRedirect)
   self.assertEqual(o.seen[0].full_url,XMLURL)
   self.assertFalse(any(k.lower() in ('authorization','cookie') for k,v in o.seen[0].headers.items()))
   with self.assertRaises(Problem):fetch_primary('https://example.org/other','xml')
   self.assertEqual(len(o.seen),1)
  for response in [Response(b'<html/>',ct='text/html'),Response(xml_fixture(),url='https://example.org/other'),Response(b'x'*(XML_MAX+1))]:
   with patch('judge_primary_evidence.urllib.request.build_opener',return_value=Opener(response)):
    with self.assertRaises(Problem):fetch_primary(XMLURL,'xml')
 def test_actual_index_and_bounded_read_receipts(self):
  calls=[];xml=xml_fixture();pdf=fake_pdf()
  def fetch(url,kind):
   calls.append((url,kind));return xml if url==XMLURL else pdf if url==PDFURL else (_ for _ in ()).throw(Problem('Unexpected third source'))
  # Use relevance-aware ranking: exact OA and publisher leads overlap
  # the topic more strongly than additional eligible sources.
  evidence=public_scholarly(TOPIC,index_fetch=index,primary_fetch=fetch)
  self.assertEqual(calls,[(XMLURL,'xml'),(PDFURL,'pdf')])
  raw=evidence['sources'];self.assertEqual(raw[0]['primary']['sha256'],hashlib.sha256(xml).hexdigest());self.assertEqual(raw[1]['primary']['sha256'],hashlib.sha256(pdf).hexdigest())
  self.assertTrue(any(r['primary']['status']=='not attempted: primary-reading cap' for r in raw));self.assertTrue(any(r['primary']['status']=='no reviewed OA or exact publisher path' for r in raw))
  reg=source_register(TOPIC,evidence);report=with_pdf(build_report(TOPIC,evidence,reg['sha256']))
  self.assertEqual((report['primary_count'],report['primary_attempts']),(2,2));self.assertEqual(report['pdf_status'],'ready')
  self.assertIn('18 ms',report['markdown']);self.assertIn('25 requests per second',report['markdown']);self.assertIn('CC BY 4.0',report['markdown']);self.assertNotIn(PRIVATE,report['markdown']);self.assertNotIn('18 ms',reg['content'])
  self.assertTrue(artifact_bytes(report,'pdf').startswith(b'%PDF-'))
 def test_transport_failure_keeps_index_no_retry(self):
  calls=[]
  def fail(url,kind):calls.append((url,kind));raise TimeoutError()
  e=public_scholarly(TOPIC,index_fetch=index,primary_fetch=fail)
  self.assertEqual(len(calls),2);self.assertEqual(len(set(calls)),2)
  reg=source_register(TOPIC,e);report=build_report(TOPIC,e,reg['sha256'])
  self.assertEqual((report['primary_count'],report['primary_attempts']),(0,2));self.assertIn('unavailable: primary retrieval',report['markdown']);self.assertNotIn('18 ms',report['markdown'])
 def test_duplicate_primary_identity_is_not_retried(self):
  raw=scholarly(TOPIC,fetch=index);first=next(r for r in raw['sources'] if r['title']==TITLE)
  second={**first,'title':'Conflicting article metadata','doi':'10.1234/other'}
  e={'query':TOPIC,'sources':[first,second],'coverage':raw['coverage'],'observed':1};calls=[]
  def fail(url,kind):calls.append((url,kind));raise TimeoutError()
  enrich(e,fail);self.assertEqual(calls,[(XMLURL,'xml')])
  self.assertEqual(second['primary']['status'],'not attempted: duplicate primary identity')
 def test_actual_user_http_and_saved_exact_files(self):
  calls=[];xml=xml_fixture();pdf=fake_pdf()
  def fetch(url,kind):calls.append((url,kind));return xml if url==XMLURL else pdf if url==PDFURL else (_ for _ in ()).throw(Problem('Unavailable primary fixture'))
  # Use actual index parser with relevance-aware rank; order and coverage are truthful.
  with tempfile.TemporaryDirectory() as td:
   path=Path(td)/'db';demo=Demo(path,search=lambda q:public_scholarly(q,index_fetch=index,primary_fetch=fetch));a,b=demo.session(),demo.session()
   srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start();host=f'http://127.0.0.1:{srv.server_port}'
   def req(route,sid=a,body=None):
    h={'Cookie':'phantom_demo='+sid}
    if body is not None:h.update({'Origin':host,'Content-Type':'application/json'})
    try:
     with urllib.request.urlopen(urllib.request.Request(host+route,headers=h,data=json.dumps(body).encode() if body is not None else None),timeout=10) as r:return r.status,r.read()
    except urllib.error.HTTPError as e:return e.code,e.read()
   try:
    self.assertEqual(req('/api/research',body={'topic':TOPIC,'consent':True})[0],202)
    for _ in range(250):
     result=demo.state(a)['runs'].get('research',{})
     if result.get('state') in ('complete','unavailable'):break
     time.sleep(.025)
    self.assertEqual(result['state'],'complete');report=result['result']['report'];self.assertEqual(report['primary_attempts'],2);self.assertEqual(report['primary_count'],2)
    md=req('/api/research-report.md');p=req('/api/research-report.pdf')
    self.assertEqual(md[0],200);self.assertEqual(p[0],200);self.assertEqual(hashlib.sha256(md[1]).hexdigest(),report['sha256']);self.assertNotIn(PRIVATE.encode(),md[1])
    self.assertEqual(req('/api/research-report.md',b)[0],404)
   finally:srv.shutdown();srv.server_close()
   restored=Demo(path,search=lambda q:self.fail('Restore must not fetch'))
   self.assertEqual(restored.research_report(a,'md'),md[1]);self.assertEqual(restored.research_report(a,'pdf'),p[1]);self.assertEqual(len(calls),2)
if __name__=='__main__':unittest.main()
