#!/usr/bin/env python3
"""Regenerate the published benchmark tables and SVGs from the checked-in CSV."""
import base64, csv, math, statistics as st, html, sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]; D=R/'data'; C=R/'docs'/'charts'; C.mkdir(parents=True,exist_ok=True)
def load(name):
 with (D/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
new_raw=load('desktop-128k-2026-12-14.csv')
old_raw=load('five-scene-128k.csv')
context_raw=load('dual-128k-context.csv')
def normalize_old(source, group):
    result=[]
    for i,x in enumerate(source,1):
        assert x['finishReason']=='stop'
        result.append(dict(batch=group,model=x['profile'],scenario=x['task'],run=str(i),rep=x['case'],
            classification=x.get('batch') or '',status='legacy_pass' if x['valid']=='True' else 'legacy_not_passed',
            state='原题验收通过' if x['valid']=='True' else '原题未通过',input=x['tokensIn'],cached=x['cachedTokens'],
            new_tokens=str(int(x['tokensIn'])-int(x['cachedTokens'])),output=x['tokensOut'],first_s=x['first_s'],tps=x['tps'],
            ram_gib=x['ram_min_gib'],vram_gib=x['mon_vram_max']))
    return result
combined=normalize_old(old_raw,'old_task')+normalize_old(context_raw,'old_context')+new_raw
columns=list(new_raw[0])
assert len(combined)==230 and len({(x['batch'],x['run']) for x in combined})==230
with (D/'desktop-128k-all-runs.csv').open('w',encoding='utf-8',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=columns,lineterminator='\n')
    writer.writeheader()
    writer.writerows(combined)
canonical=load('desktop-128k-all-runs.csv')
rows=[x for x in canonical if not x['batch'].startswith('old_')]
old=[x for x in canonical if x['batch']=='old_task']
models=('IQ4','Q2'); colors={'IQ4':'#297eac','Q2':'#10836c'}
depths=('short','8k','25k','32k','64k','96k','near128k')
names=dict(zip(depths,('约 2K','约 8K','约 25K','约 32K','约 64K','约 96K','约 122K')))
short=dict(zip(depths,('2K','8K','25K','32K','64K','96K','122K')))
stages=('cold','hot1','hot2'); stage_name=dict(zip(stages,('冷读','第 1 次续问','第 2 次续问')))
batch_name={'main':'新版主测','supp':'规范补测','chain25':'25K 续问补测','retry':'原题复跑','diag':'运行异常同题复核'}
def source(d,k):
 return 'main' if d=='8k' or (d=='32k' and k!='cold') else 'chain25' if d=='25k' else 'supp'
def pick(model,dep,stage,b):
 return [r for r in rows if (r['model'],r['scenario'],r['step'],r['batch'])==(model,dep,stage,b)]
def agg(v):
 assert v
 return dict(n=len(v),mean=st.mean(float(z['tps']) for z in v),peak=max(float(z['tps']) for z in v),first=st.median(float(z['first_s']) for z in v),inputs=[int(z.get('input',z.get('tokensIn'))) for z in v])
assert len(rows)==180 and len(old)==30
grid={(m,d,k):agg(pick(m,d,k,source(d,k))) for m in models for d in depths for k in stages}
assert len(grid)==42 and all(z['n']>=2 for z in grid.values())
for d in depths:
 for m in models:
  assert all(int(x['cached'])==0 for x in pick(m,d,'cold',source(d,'cold')))
  assert all(x['reuse_prior'] for k in stages[1:] for x in pick(m,d,k,source(d,k)))
def fm(n):return f'{n:.1f}'
def pair(z):return f'{z["mean"]:.1f} / {z["peak"]:.1f}'
def cell(d,k):
 a,b=[grid[m,d,k] for m in models]
 return f'{fm(a["mean"])} / {fm(b["mean"])}'
def range_txt(seq):
 return f'{min(seq):,}' if min(seq)==max(seq) else f'{min(seq):,}–{max(seq):,}'
def mdtable(h,rr):
 return '\n'.join(['| '+' | '.join(h)+' |','| '+' | '.join(['---']*len(h))+' |']+['| '+' | '.join(r)+' |' for r in rr])
head=['实际输入档','冷读后生成','第 1 次续问','第 2 次续问','冷读首字（秒）']
summary=[]
for d in depths:
 v=[grid[m,d,'cold'] for m in models]
 summary.append([names[d],*[cell(d,k) for k in stages],f'{v[0]["first"]:.2f} / {v[1]["first"]:.2f}'])
summary_md=mdtable(head,summary)
detail_head=['实际输入档／阶段','来源','实际输入 token','IQ4 均速 / 峰值','Q2 均速 / 峰值','首字中位（IQ4 / Q2，秒）','轮数（IQ4 / Q2）']
detail=[]
for d in depths:
 for k in stages:
  a,b=[grid[m,d,k] for m in models]
  detail.append([f'{names[d]} · {stage_name[k]}',batch_name[source(d,k)],range_txt(a['inputs']+b['inputs']),pair(a),pair(b),f'{a["first"]:.2f} / {b["first"]:.2f}',f'{a["n"]} / {b["n"]}'])
workloads=[
 ('Python 代码','old','python'),
 ('文档提取','old','document'),
 ('同会话结构化续问','old','follow-up'),
 ('中文创作','old','creative'),
 ('HTML 交互页面','old','interactive-html'),
 ('短输入 → 长篇输出','main','long-output'),
 ('定点编辑','supp','edit')]
tasks=[]
for title,b,k in workloads:
 v={}
 for m in models:
  t=[r for r in old if r['model']==m and r['scenario']==k] if b=='old' else [r for r in rows if r['model']==m and r['batch']==b and r['scenario']=='short' and r['step']==k]
  v[m]=agg(t)
 tasks.append((title,b,v))
assert pair(tasks[-1][2]['IQ4'])=='97.3 / 103.7' and pair(tasks[-1][2]['Q2'])=='110.2 / 118.7'
keyhtml=html.escape
from copy import deepcopy
from xml.etree import ElementTree as ET
NS='http://www.w3.org/2000/svg'
ET.register_namespace('',NS)
def tag(s):return '{'+NS+'}'+s
PAPER='#faf9f6'; INK='#171c23'; MUTED='#4c5968'; GRID='#eaebe9'; AXIS='#d9dee2'
colors={'IQ4':'#2460b8','Q2':'#007b73'}
def fmt(x):return f'{x:.3f}' if isinstance(x,(int,float)) else x
def add(parent,name,value=None,**kw):
 n=ET.SubElement(parent,tag(name),{k.replace('_','-'):fmt(v) for k,v in kw.items()})
 if value is not None:n.text=str(value)
 return n
def text(g,x,y,t,sz=14,c=MUTED,w=400,a='start'):
 return add(g,'text',t,x=x,y=y,font_size=str(sz),fill=c,font_weight=str(w),text_anchor=a)
def path(g,x1,y1,x2,y2,c=GRID,w=1):
 return add(g,'path',d=f'M{x1:.3f} {y1:.3f} L{x2:.3f} {y2:.3f}',stroke=c,stroke_width=str(w))
def box(g,x,y,w,h,c,rx=0):
 return add(g,'rect',x=x,y=y,width=w,height=h,rx=str(rx),fill=c)
def point(g,x,y,c,t,peak=False):
 b=add(g,'circle',cx=x,cy=y,r='5' if peak else '4',fill=PAPER if peak else c,stroke=c,stroke_width='1.8')
 add(b,'title',t)
def template(name,title,h,legend=False):
 base=ET.parse(R/'docs'/name).getroot()
 rt=ET.Element(tag('svg'),{'viewBox':f'0 0 980 {h}','role':'img'})
 add(rt,'title',title)
 bg=deepcopy(base.find(tag('rect')));bg.set('height',fmt(h));rt.append(bg)
 old_g=base.find(tag('g'));g=ET.SubElement(rt,tag('g'),old_g.attrib)
 for i in range(8 if legend else 4):
  x=deepcopy(old_g[i])
  if i==1:x.text='本地推理实测 / 2026.12.14'
  if i==2:x.text=title
  g.append(x)
 return rt,g
def svgstr(rt):return ET.tostring(rt,encoding='unicode',short_empty_elements=True)+'\n'
def draw_speed():
 rt,g=template('throughput-trend.svg','Qwen4-35B-A3B 输出速度变化',784)
 text(g,40,150,'02　分上下文生成速度',19,INK,740)
 point(g,340,145,INK,'整轮均速')
 text(g,353,150,'均速',14)
 point(g,413,145,INK,'最快整轮',True)
 text(g,426,150,'峰值',14)
 text(g,940,150,'tok/s',14,MUTED,500,'end')
 for j,m in enumerate(models):
  bx=40+j*460
  text(g,bx,187,'UD-IQ4_XS' if m=='IQ4' else 'UD-Q2_K_XL',18,INK,700)
  for i,k in enumerate(stages):
   yy=214+i*174; yb=yy+105; x0=bx+48; x1=bx+416; xseq=[x0+n*(x1-x0)/6 for n in range(7)]
   text(g,bx,yy,stage_name[k],13,MUTED,650)
   for c in (0,20,40,60,80):
    zy=yb-c*1.18
    path(g,x0-10,zy,x1+9,zy); text(g,x0-16,zy+4,c,12,MUTED,400,'end')
   prev=None
   for n,d in enumerate(depths):
    z=grid[m,d,k];u=xseq[n];cy=yb-z['mean']*1.18;py=yb-z['peak']*1.18;c=colors[m]
    if prev and prev[2]==source(d,k):path(g,prev[0],prev[1],u,cy,c,2)
    prev=(u,cy,source(d,k))
    point(g,u,py,c,f'{m} {short[d]} 峰值 {z["peak"]:.1f}',True)
    point(g,u,cy,c,f'{m} {short[d]} 均速 {z["mean"]:.1f}')
    text(g,u,yb+21,short[d],13,MUTED,500,'middle')
    text(g,u,yb+41,f'{z["mean"]:.1f}',14,c,700,'middle')
 path(g,40,739,940,739,AXIS)
 text(g,40,765,'横轴为实际输入量，档位下方标均速；只连接相邻且同批次的数据。峰值数字见明细表。',14)
 return rt
def draw_ttft():
 rt,g=template('first-token.svg','Qwen4-35B-A3B 首字等待',1580,True)
 text(g,940,143,'首字中位数 · 秒',14,MUTED,550,'end')
 oy=174
 legacy=[r for r in canonical if r['batch']=='old_context']
 for j,k in enumerate(stages):
  text(g,40,oy,('03　' if j==0 else '')+stage_name[k],19,INK,740)
  lim=100 if j==0 else 2.5
  ticks=(0,20,40,60,80,100) if j==0 else (0,.5,1,1.5,2,2.5)
  x0,x1=230,824
  records=[(f'新题 · {names[d]}',{m:grid[m,d,k]['first'] for m in models}) for d in depths]
  if j<2:
   for label,id in [('25.5K','25k'),('115K','118k')]:
    scen=id+('-lookup' if j==0 else '-follow-up')
    records.append((f'原题 · 约 {label}',{m:st.median(float(r['first_s']) for r in legacy if r['model']==m and r['scenario']==scen) for m in models}))
  for t in ticks:
   x=x0+(x1-x0)*t/lim
   text(g,x,oy+25,t,13,MUTED,400,'middle')
   path(g,x,oy+35,x,oy+43+len(records)*42)
  for idx,(label,values) in enumerate(records):
   y=oy+49+idx*42
   text(g,40,y+10,label,15,INK,700)
   path(g,40,y+37,940,y+37,AXIS if idx==6 else GRID)
   for i,m in enumerate(models):
    v=values[m];w=(x1-x0)*v/lim
    assert w<=x1-x0
    box(g,x0,y+21*i,w,10,colors[m],2)
    text(g,920,y+9+21*i,f'{v:.2f}',15,colors[m],720,'end')
  oy+=80+len(records)*42
 text(g,40,oy,'冷读轴 0–100 秒，续问轴 0–2.5 秒。原题仅有一次续问；本图统一显示中位数。',14)
 text(g,40,oy+24,'原五场景另列于结果一览。旧报告原有的首字均值口径保留在档案中。',14)
 return rt
def draw_tasks():
 legacy = [r for r in canonical if r['batch']=='old_context']
 legacy_lookup = [('25.5K 冷读', '25k-lookup'), ('25.5K 续问', '25k-follow-up'),
                  ('115K 冷读', '118k-lookup'), ('115K 续问', '118k-follow-up')]
 lookups = [(title, '旧题', {m:agg([r for r in legacy if r['model']==m and r['scenario']==k])
                              for m in models}) for title,k in legacy_lookup]
 newshort = [(f'约 2K {stage_name[k]}','新题',{m:grid[m,'short',k] for m in models}) for k in stages]
 groups = [('12 月 13 日 · 五场景',[x for x in tasks if x[1]=='old']),
           ('12 月 13 日 · 长文短 JSON 检索',lookups),
           ('12 月 14 日 · 短对话、长输出与编辑',newshort+[x for x in tasks if x[1]!='old'])]
 rt,g=template('daily.svg','Qwen4-35B-A3B 新旧题测速总览',1225)
 text(g,40,148,'01　各任务生成速度',20,INK,740)
 text(g,940,176,'单位：tok/s',15,MUTED,500,'end')
 box(g,40,165,12,10,colors['IQ4'],2);text(g,61,176,'IQ4',15,colors['IQ4'],700)
 box(g,123,165,12,10,colors['Q2'],2);text(g,144,176,'Q2',15,colors['Q2'],700)
 box(g,244,165,22,8,INK,2);text(g,275,176,'整轮均速',14,INK,550)
 point(g,385,170,INK,'最高完整请求',True);text(g,399,176,'最快整轮',14,INK,550)
 x0=244; x1=734; scale=(x1-x0)/130
 for n in range(0,121,20):
  x=x0+n*scale;path(g,x,225,x,1130);text(g,x,214,n,14,MUTED,500,'middle')
 text(g,40,214,'测试任务',14,MUTED,650)
 text(g,827,214,'均速',15,INK,750,'end')
 text(g,918,214,'峰值',15,INK,750,'end')
 path(g,762,225,762,1130,AXIS)
 y=237
 for label,items in groups:
  box(g,40,y,900,29,'#efeeea',3);text(g,51,y+20,label,15,INK,720);y+=39
  for title,_,arms in items:
   text(g,49,y+21,title,16,INK,650)
   path(g,40,y+45,940,y+45)
   for j,m in enumerate(models):
    z=arms[m];w=scale*z['mean']; peak=x0+scale*z['peak']; yy=y+22*j
    assert 0<w and x0<=peak<=x1
    box(g,x0,yy+1,w,10,colors[m],2)
    point(g,peak,yy+6,colors[m],f'{m} {title} 峰值 {z["peak"]:.1f} tok/s',True)
    text(g,827,yy+11,f'{z["mean"]:.1f}',15,colors[m],750,'end')
    text(g,918,yy+11,f'{z["peak"]:.1f}',15,colors[m],550,'end')
   y+=52
  y+=13
 assert y<1130
 text(g,40,1162,'同一任务中，蓝色为 IQ4、绿色为 Q2。原题和新题并列展示，不代表前后提速。',15)
 text(g,40,1188,'新题长上下文各档见下一部分；原题短 JSON 与新题长文生成不混算。',15)
 return rt
rendered=[('desktop-task-throughput.svg',draw_tasks()),('desktop-context-throughput.svg',draw_speed()),('desktop-context-ttft.svg',draw_ttft())]
for f,svgroot in rendered:(C/f).write_text(svgstr(svgroot),encoding='utf8')
total=sum(int(x.get('viewBox').split()[-1]) for _,x in rendered)
overview=ET.Element(tag('svg'),{'role':'img','viewBox':f'0 0 980 {total}'})
add(overview,'title','Qwen4-35B-A3B 双 128K 实测总览')
y=0
for _,source_svg in rendered:
 x=deepcopy(source_svg);hh=int(x.get('viewBox').split()[-1])
 x.attrib.update(x='0',y=fmt(y),width='980',height=fmt(hh));overview.append(x);y+=hh
(C/'desktop-overview.svg').write_text(svgstr(overview),encoding='utf8')

def html_table(head,body):
 return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+keyhtml(t)+'</th>' for t in head)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+keyhtml(t)+'</td>' for t in r)+'</tr>' for r in body)+'</tbody></table></div>'
def rewrite_region(s,start,end,body):
 a=s.index(start)+len(start);b=s.index(end,a);return s[:a]+'\n'+body.strip()+'\n'+s[b:]
images='![新旧题测速总览：分任务生成速度、上下文分档与首字等待](docs/charts/desktop-overview.svg)'
block=f"""### 新版标准性能测速

**IQ4 / Q2，生成均速单位 tok/s；首字为中位数。** 新测共 180 轮正常计时列入数据，每格至少 2 轮。两项续问均在同一对话；冷读从非复用状态开始。分档按实际输入量，不是只看 128K 上限。

{summary_md}

- 32K 冷读取规范补测，续问取主测；25K 取长文续问补测；约 8K 取主测，64K–122K 取规范补测。具体输入、样本数、峰值和来源见详细报告。
- 约 122K 冷读首字为 **95.13 / 76.92 秒**；第二次续问为 **1.03 / 0.56 秒**。两种延迟不能合在一起。
- 四轮明显异常未纳入新版 CSV；短输出、低复用和编辑不符保留真实计时，并在逐轮数据中标注。不同批次和题面不混算提速百分比。

"""
read=R/'README.md';s=read.read_text(encoding='utf8')
total={}
for m in models:
    vv=[(float(x['tps']), x['step']=='edit', x['state']) for x in canonical if x['model']==m]
    no_edit=[v[0] for v in vv if not v[1]]
    best=max(vv)
    total[m]=dict(n=len(vv),mean=st.mean(v[0] for v in vv),peak=best[0],peak_note=('编辑不符' if best[2]=='编辑结果不符' else '编辑'),non_edit=st.mean(no_edit), non_edit_n=len(no_edit))
assert total['IQ4']['n']+total['Q2']['n']==230
check_columns=['汇总指标（新旧有效计时合计）','UD-IQ4_XS','UD-Q2_K_XL']
check_rows=[
 ['样本数（轮）',*[str(total[m]['n']) for m in models]],
 ['生成均速（tok/s）',*[fm(total[m]['mean']) for m in models]],
 ['生成均速，不含定点编辑（tok/s）',*[fm(total[m]['non_edit'])+f"（{total[m]['non_edit_n']} 轮）" for m in models]],
 ['最高完整请求（tok/s）',*[fm(total[m]['peak'])+'（'+total[m]['peak_note']+'）' for m in models]],
 ['约 122K 冷读首字中位数（秒）',*[f'{grid[m,"near128k","cold"]["first"]:.2f}' for m in models]],
 ['约 122K 第 2 次续问首字中位数（秒）',*[f'{grid[m,"near128k","hot2"]["first"]:.2f}' for m in models]]]
overview=mdtable(check_columns,check_rows)
overview_note='230 轮 = 原仓库 50 轮 + 12 月 14 日新增 180 轮。先算每轮的生成 token 数 ÷ 解码时间，再对各轮速度做算术平均；两款的任务分布和样本数不完全相同，不用这个均值比较调优涨幅。生成速度不含预填充；峰值指整轮平均，不是瞬时速度。短输出、部分复用或编辑不符的正常计时照收，只排除 4 轮异常（IQ4 短对话 3 轮异常降速、122K 冷读 1 轮首字异常）。原五场景成绩见原报告和 CSV。'
s=rewrite_region(s,'<!-- desktop-headline-start -->','<!-- desktop-headline-end -->',overview+'\n\n'+overview_note)
s=rewrite_region(s,'<!-- desktop-speed-start -->','<!-- desktop-speed-end -->',block)
s=rewrite_region(s,'<!-- desktop-charts-start -->','<!-- desktop-charts-end -->',
    '### 新旧题测速总览\n\n同一张长图展示原题与新题。蓝色为 IQ4，绿色为 Q2；任务图右侧分列均速与峰值，不同题面不混算成绩。\n\n'+images+
    '\n\n[查看原始图表存档](docs/report.html)')
read.write_text(s,encoding='utf8')
rep=R/'docs'/'desktop-128k-report.html';s=rep.read_text(encoding='utf8')
imgs='<div>'+ (C/'desktop-overview.svg').read_text(encoding='utf8') +'</div>'
download_path=D/'desktop-128k-all-runs.csv'
payload=base64.b64encode(download_path.read_bytes()).decode('ascii')
csv_link=f'<a href="data:text/csv;charset=utf-8;base64,{payload}" download="desktop-128k-all-runs.csv">下载统一 CSV（230 轮）</a>'
body='<h3>结果一览 · 230 轮合计</h3>'+html_table(check_columns,check_rows)+'<p>'+keyhtml(overview_note)+'</p><p>'+csv_link+'</p><div class="chartgrid">'+imgs+'</div>'+html_table(detail_head,detail)
rep.write_text(rewrite_region(s,'<!-- desktop-detail-start -->','<!-- desktop-detail-end -->',body),encoding='utf8')
print(f'generated {len(canonical)} canonical rows, {len(grid)} context cells, 3 original-style panels and overview')
