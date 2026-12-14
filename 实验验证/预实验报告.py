from pathlib import Path
import json, csv,html,statistics,sys
D=Path(__file__).resolve().parent;O=D/'05_运行结果'/sys.argv[1]
def read(p):return json.loads(p.read_text('utf8'))
def pct(x):return '—' if x==None else f'{x:.2%}'
def val(x):return '—' if x==None else f'{float(x):.6g}'
def esc(x):return html.escape(str(x))
rows=list(csv.DictReader((O/'读图明细.csv').open(encoding='utf-8-sig')))
raw={r['tag']:r for r in map(json.loads,(O/'raw.jsonl').read_text('utf8').splitlines())}
meta=read(O/'run.json');stats=read(O/'汇总.json')
inputs=read(D/'01_真实读图/任务.json');gold=read(D/'04_评分专用/真实答案.json')
names={'hybrid':'ChartAudit 协同解析','vlm':'视觉模型基线','cv':'传统视觉与 OCR'}
lookup={(r['id'],r['method']):r for r in rows}
both=[r['id'] for r in rows if r['method']=='vlm' and r['pred'] and lookup[r['id'],'hybrid']['pred']]
def outcome(r):
 if r['error']:return '执行失败'
 if r['target']=='X':return '无法匹配'
 if not r['pred']:return '缺少读数'
 return '通过' if int(r['pass5']) else '超出容差'
def bar(m):
 s=stats[m];subset=[lookup[i,m] for i in both]
 print(m,s, {k:sum(outcome(r)==k for r in rows if r['method']==m) for k in ['执行失败','无法匹配','缺少读数','通过','超出容差']})
 return f"""<tr><th>{names[m]}</th><td>{s['valid']} / 20</td><td>{pct(s['acc2'])}</td><td><b>{pct(s['acc5'])}</b><div style="width:{s['acc5']*100}%"></div></td><td>{pct(s['mape'])}</td><td>{s['mean_seconds']:.1f} s</td></tr>"""
def pair(m):
 sub=[lookup[i,m] for i in both]
 if not sub:return ''
 print(m,'paired',len(sub),sum(int(r['pass5']) for r in sub),statistics.mean(float(r['relative_error']) for r in sub))
 return f"{names[m]} 在相同的 {len(sub)} 题中通过 {sum(int(r['pass5']) for r in sub)} 题，平均绝对百分比误差为 {pct(statistics.mean(float(r['relative_error']) for r in sub))}。"
def card(i):
 id=i['id'];a=gold[id];ls='';flags=[];extra=''
 for m in names:
  r=lookup[id,m];q=raw[next(k for k,x in raw.items() if x['id']==id and x['method']==m)]
  status=outcome(r);flags.append(status)
  if r['target']!='X':
   rec=q['rows'][int(r['target'])];desc=' / '.join(str(rec.get(k) or '') for k in ['category','series','status'])
   if rec.get('reason'):desc+=' · '+str(rec['reason'])
  else:desc=r['error'] or f"{len(q['rows'])} 行，不能唯一匹配"
  color='#126752' if status=='通过' else '#a84d28'
  ls+=f"""<tr><th>{names[m]}</th><td>{val(r['pred'] or None)}</td><td>{pct(float(r['relative_error']) if r['relative_error'] else None)}</td><td style="color:{color}">{status}</td><td>{esc(desc)}</td></tr>"""
 if id in ['P004','P012']:extra='共享图例在当前子图外，可能影响分组。'
 if id=='P012':extra+=' 依据论文整图图例将深灰第三柱对应到 DM2。'
 if id=='P017':extra+=' 传统视觉把图标题读为单位，按预设规则未计有效读数。'
 if id in ['P014','P018']:extra='数据集标为 bar，实际目标为点线或符号，需单独解释。'
 if id=='P001':extra='原图包含大量极窄柱与密集标签。'
 if id=='P004':extra+=' 盲选时依据整图共享图例将黑色系列对应到 Saline。'
 return f"""<article data-state="{flags[0]}"><h2>{id}　<span>{esc(a['chart_type'])}　·　{esc(a['doi'])}</span></h2><p>{esc(i['question'])}</p>
 <section><a href="{id}.png"><img loading="lazy" src="{id}.png"></a><aside>
 <p><b>标准值 {val(a['gold_value'])} {esc(a['unit'])}</b>　<a href="../../01_真实读图/图片/{i['image']}">论文原图</a>　<a href="../../04_评分专用/真实源表/{a['local_source']}">源表</a></p>
 <table><tr><th>方法</th><th>读数</th><th>相对误差</th><th>5% 判定</th><th>目标 / 状态</th></tr>{ls}</table>
 <p>{extra}</p><details><summary>标准答案计算依据</summary><pre>{esc(json.dumps(a.get('recipe'),ensure_ascii=False,indent=2))}</pre></details></aside></section></article>"""
doc=f'''<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ChartAudit · 20 张读图预实验</title>
<style>body{{max-width:1320px;margin:30px auto;background:#f2f5fa;color:#16253c;padding:0 3%;font:16px/1.65 "Microsoft YaHei",sans-serif}}h1{{font-size:33px;margin:8px 0}}h2{{font-size:21px}}small,span{{font-size:14px;color:#526982}}main,article{{background:white;padding:18px 28px;margin-bottom:20px;border:1px solid #dae4f1}}article{{border-top:3px solid #22559c}}section{{display:grid;grid-template-columns:30% 1fr;gap:22px}}aside{{min-width:0;overflow:auto}}img{{max-height:300px;width:100%;object-fit:contain}}table{{border-collapse:collapse;width:100%;font-size:14px}}td,th{{text-align:left;padding:9px;border-bottom:1px solid #d6dfed}}th{{color:#204577}} article th{{min-width:90px}} article td:last-child{{min-width:145px;overflow-wrap:anywhere}}td div{{background:#286ac1;height:5px}}a{{color:#225aa0}}nav{{position:sticky;top:0;background:#f2f5fa;padding:12px 0}}button{{cursor:pointer;font:inherit;background:white;border:1px solid #b6c8df;padding:6px 14px;margin:3px}}button.active{{color:white;background:#164f95}}pre{{white-space:pre-wrap;word-break:break-word}}@media(max-width:900px){{section{{display:block}}main,article{{overflow:auto;padding:12px}}}}</style>
<small>CHARTAUDIT　/　实验验证　·　P001–P020　/　{O.name}</small><h1>20 张科研图表读数预实验</h1>
<main><b>三种方法的首次运行结果</b><p>相同子图，每图一个预定目标。5% 通过率的分母固定为 20，未匹配、执行失败和无读数均未通过。平均误差只统计有效读数。</p>
<table><tr><th>方法</th><th>有效读数</th><th>2% 通过率</th><th>5% 通过率</th><th>平均绝对百分比误差</th><th>平均耗时</th></tr>{''.join(map(bar,names))}</table>
<h2>协同解析的 12 道未通过题</h2>
<p><b>9 道已匹配，但未输出数值。</b> P002、P012、P020 轴拟合残差过大。P005、P013、P017 超出标注刻度范围。P014、P018 数值轴判定受阻。P011 未返回有效读数，原因尚需核查。</p>
<p><b>2 道未能匹配。</b> P006、P009 未找到可唯一确认的目标行。<b>1 道执行失败。</b> P001 返回格式校验未通过。</p>
<p>8 道有效读数全部处于 5% 容差内，覆盖范围仍有限。平均误差 0.66% 仅适用于这 8 道，不能作为全部 20 道的平均误差。</p>
<h2>共同有效题目</h2><p>{pair('hybrid')}{pair('vlm')} 该子集只比较读数偏差，不能代表全组准确率。</p>
<details open><summary>如何解释结果</summary><p>按类别和系列盲选候选行，未用标准数值挑选。复核标记保留在明细中。有数值且目标明确的待复核行也参与数值评分。模型使用项目 ecloud 配置（deepseek-v4.1-flash），四个并发工作线程，内部可能有重试。两条模型路径提示词不同。原图含密集柱、横向条形及点线图，结果仅用于识别流程问题，不能外推为全系统准确率。未上传标准答案或源表给模型。</p></details>
<a href="读图明细.csv">逐题 CSV</a>　<a href="汇总.json">统计 JSON</a>　<a href="盲选.csv">目标匹配</a>　<a href="boxes.json">裁剪坐标</a>　<a href="raw.jsonl">原始返回</a></main>
<nav>按协同解析筛选　{''.join('<button>'+s+'</button>' for s in ['全部','通过','超出容差','无法匹配','缺少读数','执行失败'])}</nav>
{''.join(card(i) for i in inputs[:20])}<script>const bs=document.querySelectorAll('button');bs.forEach(b=>b.onclick=()=>{{bs.forEach(x=>x.classList.toggle('active',x===b));document.querySelectorAll('article').forEach(a=>a.hidden=b.textContent!='全部'&&a.dataset.state!=b.textContent)}});bs[0].click()</script></html>'''
(O/'预实验报告.html').write_text(doc,'utf8')
