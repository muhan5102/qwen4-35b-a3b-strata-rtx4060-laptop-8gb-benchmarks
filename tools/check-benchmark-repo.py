#!/usr/bin/env python3
"""Verify the benchmark repository's published data and presentation, offline."""
import base64,csv,hashlib,html,json,re,statistics as st,subprocess,sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET
R=Path(__file__).resolve().parents[1]
def data(name):
 with (R/'data'/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def read(p):
 return p.read_text(encoding='utf-8-sig')
def run(*args):
 return subprocess.check_output([sys.executable,'-X','utf8','-B',*args],cwd=R)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
out=[R/'README.md',R/'data'/'desktop-128k-all-runs.csv',R/'docs'/'desktop-128k-report.html',*sorted((R/'docs'/'charts').glob('*.svg'))]
assert len(out)==7
first={p:digest(p) for p in out}
run('tools/render-desktop-speed-report.py');assert first=={p:digest(p) for p in out},'generated assets drifted'
legacy=[data('five-scene-128k.csv'),data('dual-128k-context.csv')]
new=data('desktop-128k-2026-12-14.csv');a=data('desktop-128k-all-runs.csv')
assert list(map(len,legacy))==[30,20] and len(new)==180 and len(a)==230
assert Counter(x['batch'] for x in a)==dict(old_task=30,old_context=20,main=90,supp=64,retry=8,diag=6,chain25=12)
assert Counter(x['model'] for x in a)==dict(IQ4=118,Q2=112)
assert len({(x['batch'],x['run']) for x in a})==230
assert a[50:]==new,'new source table differs from canonical'
for slice0,src in [(a[:30],legacy[0]),(a[30:50],legacy[1])]:
 for u,v in zip(slice0,src):
  assert all(u[k]==v[z] for k,z in dict(model='profile',scenario='task',input='tokensIn',cached='cachedTokens',output='tokensOut',first_s='first_s',tps='tps').items())
  assert not u['prefill_ms'] and not u['prefill_tps']
for x in a:
 assert 0<=int(x['cached'])<=int(x['input']) and int(x['new_tokens'])==int(x['input'])-int(x['cached'])
 assert int(x['output'])>0 and float(x['first_s'])>0 and float(x['tps'])>0
 if x['prefill_ms']:assert abs(float(x['prefill_tps'])-int(x['new_tokens'])*1000/float(x['prefill_ms']))<.002
 if x['wall_s']:assert float(x['first_s'])<=float(x['wall_s'])
readme=read(R/'README.md');report=read(R/'docs'/'desktop-128k-report.html')
legacy_report=read(R/'docs'/'report.html')
class Parse(HTMLParser):
 def __init__(self):super().__init__(); self.ids=set();self.links=[];self.download={};self.nsvg=0
 def handle_starttag(self,tag,seq):
  a=dict(seq)
  if a.get('id'):
   assert a['id'] not in self.ids, 'duplicated HTML id '+a['id'];self.ids.add(a['id'])
  if tag=='svg':self.nsvg+=1
  for k in ('href','src'):
   if k in a:self.links.append(a[k])
  if a.get('download'):self.download[a['download']]=a['href']
def parse(s):
 p=Parse();p.feed(s)
 assert all(x[1:] in p.ids for x in p.links if x.startswith('#'))
 return p
def payload(url):
 assert ';base64,' in url
 return base64.b64decode(url.split(',',1)[1],validate=True).replace(b'\r\n',b'\n')
for txt,names in [(legacy_report,['five-scene-128k.csv','dual-128k-context.csv']),(report,['desktop-128k-all-runs.csv'])]:
 p=parse(txt)
 assert sorted(p.download)==sorted(names)
 for f in names:assert payload(p.download[f])==(R/'data'/f).read_bytes().replace(b'\r\n',b'\n'),f+' embedded copy drifted'
for m in ('IQ4','Q2'):
 z=[x for x in a if x['model']==m]
 vals=[float(x['tps']) for x in z]
 for needle in (str(len(z)),f'{st.mean(vals):.1f}',f'{max(vals):.1f}',f'{st.mean(float(x["tps"]) for x in z if x["step"]!="edit"):.1f}'):
  assert needle in readme.split('<!-- desktop-headline-start -->')[1].split('<!-- desktop-headline-end -->')[0]
  assert needle in report.split('结果一览 · 230 轮合计')[1].split('</table>')[0]
depths=('short','8k','25k','32k','64k','96k','near128k');stages=('cold','hot1','hot2')
for d in depths:
 for stage in stages:
  b='main' if d=='8k' or (d=='32k' and stage!='cold') else 'chain25' if d=='25k' else 'supp'
  for m in ('IQ4','Q2'):
   z=[x for x in a if (x['batch'],x['model'],x['scenario'],x['step'])==(b,m,d,stage)]
   assert len(z)>=2
   assert all(int(x['cached'])==0 for x in z) if stage=='cold' else all(x['reuse_prior'] for x in z)
for f in list((R/'docs').glob('*.svg'))+list((R/'docs/charts').glob('*.svg')):
 svg=read(f);ET.fromstring(svg)
 if f.name=='desktop-overview.svg':
  assert svg.strip() in report,'README and offline report must share one combined chart'
  for label in ('12 月 13 日 · 五场景','12 月 13 日 · 长文短 JSON 检索','12 月 14 日 · 短对话、长输出与编辑','原题 · 约 25.5K','新题 · 约 25K'):
   assert label in svg,label
block_charts=readme.split('## 分项图',1)[1].split('## 报告与原始记录',1)[0]
assert block_charts.count('![')==1 and 'docs/charts/desktop-overview.svg' in block_charts
mds=list(R.glob('*.md'))+list((R/'docs').glob('*.md'))
for p in mds:
 for href in re.findall(r'\]\(([^)]+)\)',read(p)):
  if not href.startswith(('https://','http://','#')):
   assert (p.parent/href.split('#')[0]).is_file(),(str(p.relative_to(R)),href)
for s in (R/'profiles').glob('*.json'):json.loads(read(s))
for f,kv,chunk,res in [('iq4',8192,4096,12),('q2',16384,8192,13)]:
 p=json.loads(read(R/'profiles'/f'{f}.json'));argv=p['args']
 want={'--max-context':'131072','--kv':'q4_0','--spec':'2','--prefill':str(chunk),'--kv-resident':str(kv),'--resident-budget-gib':str(res),'--vram-reserve-mib':'256'}
 for k,v in want.items():assert argv[argv.index(k)+1]==v
 assert ('--adapt-async' in argv)==(f=='iq4')
for s in (R/'tools').glob('*.py'):compile(read(s),s.name,'exec')
fixture=json.loads(run('tools/emit-benchmark-fixtures.py'))
assert len(fixture['fixtures'] if isinstance(fixture,dict) and 'fixtures' in fixture else fixture['cases'] if isinstance(fixture,dict) and 'cases' in fixture else fixture)==23
desktop = [json.loads(line) for line in run('tools/emit-desktop-speed-fixtures.py').splitlines()]
assert len(desktop)==184 and sum(r['included'] for r in desktop)==180
assert {(r['batch'],r['run'],r['model']) for r in new} == {
    (r['batch'],r['run'],r['model']) for r in desktop if r['included']
}, 'exported fixtures do not map to the public speed CSV'
by_case={(r['batch'],r['case']):r for r in desktop}
for r in desktop:
 if r['history_from']:
  prev=by_case[(r['batch'],r['history_from'])]
  assert prev['model']==r['model'] and int(prev['run'])<int(r['run'])
 if r['expected_edit']:
  assert r['expected_edit'] in (r['message'].split('====\n')[-1].replace('[待核]','[已核]'),r['message'].split('\n',1)[-1].replace('。','；'))
assert b'--verify-sha256' in run('tools/make-run-config.py','--help')
for f in (R/'README.md',*list((R/'docs').glob('*.*')),*list((R/'docs/charts').glob('*.svg')),*list((R/'data').glob('*.csv')),*list((R/'profiles').glob('*.json')),*list((R/'tools').glob('*.py'))):
 if f.suffix in ('.md','.html','.svg','.csv','.json','.py'):
  assert not re.search(r'(?i)(gh[oprsu]_[a-z0-9]{15,}|(?:10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+)|[a-z]:[\\/]users[\\/]|req_[0-9a-f]{8}|@gmail\.com)',read(f)),str(f.relative_to(R))
print('PASS: source identity; 230 rows and 42 cells; legacy/current embedded CSVs; SVG and links; profiles; 23 original + 184 desktop fixture steps; privacy; deterministic regeneration')
