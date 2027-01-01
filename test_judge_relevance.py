"""Real public-scholarly parser over bounded synthetic index and primary bytes."""
import tempfile,unittest,time,hashlib
from pathlib import Path
from judge_primary_evidence import public_scholarly,canonical_pmc,relevance
from judge_described_research import clean_proposed_topic,source_register
from judge_muse import task_envelope,retained_task_plan
from project_artifact import canonical
from judge import Demo
TOPIC="Urban tree cover summertime heat exposure"
TITLE="Urban tree canopy and summer heat exposure in neighborhoods"
TITLE2="City vegetation cooling and summertime temperature exposure"
XML= b'''<article><front><article-meta><article-id pub-id-type="pmc">PMC1234567</article-id><article-id pub-id-type="doi">10.1234/canopy</article-id><title-group><article-title>Urban tree canopy and summer heat exposure in neighborhoods</article-title></title-group><permissions><license href="https://creativecommons.org/licenses/by/4.0/"/></permissions></article-meta></front><body><sec><title>Methods</title><p>Researchers measured summer heat exposure across 42 urban sites with varied canopy.</p></sec><sec><title>Results</title><p>Urban tree canopy was associated with lower summertime heat exposure at monitored sites.</p></sec></body></article>'''
def index_fixture(url,mode='both'):
 if url.startswith('https://api.crossref.org/'):
  items=[{'DOI':'10.1234/tree-rings','title':['Tree rings and heat conduction in a wood sample']},{'DOI':'10.1234/heat-electro','title':['Heat conduction in electronic circuits']},{'DOI':'10.1234/tree-seed','title':['Tree seed germination under greenhouse conditions']}]
  if mode!='offtopic':items.append({'DOI':'10.1234/canopy','title':[TITLE]})
  return {'message':{'items':items}}
 results=[{'id':'777','source':'MED','title':'Temperature in chemical reactors','abstractText':'The heat exposure of a metal block was modeled.'}]
 if mode=='both':
  results += [{'id':'1','source':'MED','title':TITLE,'doi':'10.1234/canopy','pmcid':'PMC1234567','isOpenAccess':'Y','abstractText':'We measured urban tree canopy and summertime heat exposure at 42 neighborhood sites. Canopy was associated with lower heat exposure in paired urban sites.'},{'id':'2','source':'MED','title':TITLE2,'doi':'10.1234/city','abstractText':'We assessed summertime temperature exposure near urban vegetation and canopy. Street shade was compared across 24 city sites.'}]
 return {'resultList':{'result':results}}
class RelevanceTests(unittest.TestCase):
 def test_clean_topic_and_legacy_plan(self):
  phrase='Recent scholarly studies about urban tree cover and summertime heat exposure, with research brief and sources'
  expected='urban tree cover and summertime heat exposure'
  self.assertEqual(clean_proposed_topic(phrase),expected)
  _,plan=task_envelope(canonical({'answer':'Ready','action':{'kind':'research','value':phrase,'mode':'none'}}));self.assertEqual(plan['value'],expected)
  old={'kind':'research','value':phrase,'mode':'none'};record=canonical({'action':old,'sha256':hashlib.sha256(canonical(old).encode()).hexdigest()});self.assertEqual(retained_task_plan(record)['action'],old)
  self.assertEqual(clean_proposed_topic('Climate adaptation 2015 to 2024'),'Climate adaptation 2015 to 2024')
 def test_irrelevance_and_dedupe_abstract_primary(self):
  indexes=[];reads=[]
  def index(url):indexes.append(url);return index_fixture(url)
  def primary(url,kind):reads.append((url,kind));self.assertEqual(url,canonical_pmc('PMC1234567'));return XML
  evidence=public_scholarly(TOPIC,index_fetch=index,primary_fetch=primary)
  self.assertEqual(len(indexes),2);self.assertEqual(len(reads),1)
  self.assertEqual([x['title'] for x in evidence['sources']],[TITLE,TITLE2]);self.assertEqual(evidence['sources'][0]['basis'],'abstract');self.assertTrue(evidence['sources'][0]['primary']['status'].startswith('read:'))
  self.assertEqual(evidence['relevance'],{'candidates':6,'retained':2,'excluded':4,'method':'bounded lexical concept overlap, title anchor, abstract preferred'})
  reg=source_register(TOPIC,evidence);self.assertIn('4 excluded',reg['content']);self.assertNotIn('Tree rings',reg['content'])
 def test_general_other_topic(self):
  q="Marine microplastic filtration"
  self.assertTrue(relevance(q,{"title":"Microplastic filtration in marine environments","basis":"bibliographic metadata"})["accepted"])
  self.assertFalse(relevance(q,{"title":"Marine diesel engine repair","basis":"bibliographic metadata"})["accepted"])
  self.assertTrue(relevance("Literature on daylight and adult sleep",{"title":"Daylight exposure and sleep","basis":"abstract","abstract":"Adult participants were monitored across daylight exposure conditions."})["accepted"])
 def test_insufficient_and_metadata_only(self):
  with tempfile.TemporaryDirectory() as td:
   for mode in ('offtopic','metadata'):
    demo=Demo(Path(td)/(mode+'.sqlite'),search=lambda q:public_scholarly(q,index_fetch=lambda url:index_fixture(url,mode),primary_fetch=lambda *_:self.fail('No relevant OA candidate')));sid=demo.session();demo.submit(sid,'research',TOPIC)
    for _ in range(100):
     r=demo.state(sid)['runs']['research']
     if r['state'] not in ('pending','running'):break
     time.sleep(.02)
    if mode=='offtopic':self.assertEqual(r['state'],'unavailable');self.assertIn('No sufficiently relevant',r['result']['message'])
    else:self.assertEqual(r['state'],'complete');self.assertIn('Relevant bibliographic leads only',r['result']['report_unavailable']);self.assertNotIn('report',r['result'])
