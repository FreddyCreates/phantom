import base64,hashlib,json,tempfile,threading,time,unittest,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch
from judge import Demo,server
from judge_research_report import build_report,with_pdf,artifact_bytes
from judge_described_research import source_register
TOPIC='Urban tree canopy cooling'
class Report(unittest.TestCase):
 def evidence(self,topic=TOPIC):
  return {'query':topic,'observed':1767140000,'coverage':[{'provider':'Crossref','status':'retrieved','count':1},{'provider':'Europe PMC','status':'retrieved','count':2}],'sources':[
    {'id':'S1','provider':'Crossref','title':topic+' neighborhood shade patterns','authors':'Example A','year':'2025','url':'https://doi.org/10.1234/source1','basis':'bibliographic metadata'},
    {'id':'S2','provider':'Europe PMC','title':topic+' neighborhood shade measurements','authors':'Example B','year':'2024','url':'https://europepmc.org/article/MED/10001','basis':'abstract','abstract':'A controlled experiment with 42 sites and a comparison baseline. The confidence interval was recorded. A synthetic quantitative mention of 12%. Never reproduce this synthetic sentence verbatim.'},
    {'id':'S3','provider':'Europe PMC','title':topic+' shade model','authors':'Example C','year':'2023','url':'https://europepmc.org/article/MED/10002','basis':'abstract','abstract':'A numerical simulation was conducted. Sample size = 30. Synthetic fixture, not a scientific study.'}]}
 def test_report_evidence_mapping_and_integrity(self):
  e=self.evidence();r=source_register(TOPIC,e);report=build_report(TOPIC,e,r['sha256']);text=report['markdown'];self.assertEqual(report['abstract_count'],2);self.assertEqual(report['metadata_count'],1);self.assertEqual(report['sha256'],hashlib.sha256(text.encode()).hexdigest());self.assertIn('shade: 3 records [S1], [S2], [S3]',text);self.assertIn('Experimental or controlled comparison: 1 abstract [S2]',text);self.assertIn('Modeling or simulation: 1 abstract [S3]',text);self.assertIn('42 sites',text);self.assertIn('12%',text);self.assertNotIn('Never reproduce this synthetic sentence verbatim.',text);self.assertNotIn('A numerical simulation was conducted.',text);self.assertIn('not establish an effect size',text);self.assertIn('Source register SHA-256: '+r['sha256'],text);self.assertEqual(artifact_bytes(report,'md'),text.encode());self.assertRaises(ValueError,artifact_bytes,{**report,'markdown':text+'tamper'},'md')
  pdf=with_pdf(report);self.assertEqual(pdf['pdf_status'],'ready');raw=artifact_bytes(pdf,'pdf');self.assertTrue(raw.startswith(b'%PDF-'));self.assertEqual(hashlib.sha256(raw).hexdigest(),pdf['pdf_sha256']);self.assertRaises(ValueError,artifact_bytes,{**pdf,'pdf_sha256':'0'*64},'pdf')
 def test_metadata_only_and_pdf_unavailable(self):
  e=self.evidence();e['sources']=e['sources'][:1];r=source_register(TOPIC,e);report=build_report(TOPIC,e,r['sha256']);self.assertEqual(report['abstract_count'],0);self.assertIn('No abstract or full-text content was retained',report['markdown']);self.assertIn('Method coverage cannot be assessed',report['markdown']);self.assertNotIn('A controlled experiment',report['markdown']);
  with patch('judge_research_report.pdf_available',return_value=False):self.assertEqual(with_pdf(report)['pdf_status'],'unavailable')
 def test_no_unreviewed_urls_or_topic_mismatch(self):
  e=self.evidence();r=source_register(TOPIC,e);e['sources'][1]['url']='https://example.org/private';self.assertRaises(ValueError,build_report,TOPIC,e,r['sha256']);self.assertRaises(ValueError,build_report,'Another topic',e,r['sha256'])
 def test_actual_server_persisted_exports_and_tenant_continuity(self):
  with tempfile.TemporaryDirectory() as td:
   path=Path(td)/'judge.sqlite';calls=[];demo=Demo(path,search=lambda q:(calls.append(q),self.evidence(q))[1]);a,b=demo.session(),demo.session();demo.submit(a,'research',TOPIC)
   for _ in range(200):
    run=demo.state(a)['runs'].get('research',{})
    if run.get('state') in ('complete','unavailable'):break
    time.sleep(.025)
   self.assertEqual(run['state'],'complete');r=run['result'];self.assertNotIn('pdf_base64',r['report']);self.assertNotIn('Never reproduce',json.dumps(r));self.assertEqual(calls,[TOPIC]);pdf=demo.research_report(a,'pdf');md=demo.research_report(a,'md');self.assertEqual(hashlib.sha256(pdf).hexdigest(),r['report']['pdf_sha256']);self.assertEqual(hashlib.sha256(md).hexdigest(),r['report']['sha256'])
   reopened=Demo(path,search=lambda q:self.fail('recovery cannot fetch again'));self.assertEqual(reopened.research_report(a,'pdf'),pdf);self.assertEqual(reopened.research_report(a,'md'),md)
   srv=server(reopened,0);threading.Thread(target=srv.serve_forever,daemon=True).start();host='http://127.0.0.1:'+str(srv.server_port)
   def req(route,cookie=None):
    try:
     with urllib.request.urlopen(urllib.request.Request(host+route,headers={'Cookie':'phantom_demo='+cookie} if cookie else {})) as x:return x.status,x.read(),x.headers
    except urllib.error.HTTPError as x:return x.code,x.read(),x.headers
   try:
    for route,expected in (('/api/research-report.md',md),('/api/research-report.pdf',pdf),('/api/research.md',r['content'].encode())):
     status,body,headers=req(route,a);self.assertEqual(status,200);self.assertEqual(body,expected);self.assertEqual(headers['Cache-Control'],'no-store');self.assertIn('attachment',headers['Content-Disposition']);self.assertEqual(req(route,b)[0],404);self.assertEqual(req(route)[0],401)
   finally:srv.shutdown();srv.server_close()
if __name__=='__main__':unittest.main()
