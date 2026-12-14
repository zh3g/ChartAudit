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
 return f"""<tr><th>{names[m]}</th><td>{s['valid']} / 100</td><td>{pct(s['acc2'])}</td><td><b>{pct(s['acc5'])}</b><div style="width:{s['acc5']*100}%"></div></td><td>{pct(s['mape'])}</td><td>{s['mean_seconds']:.1f} s</td></tr>"""
def pair(m):
 sub=[lookup[i,m] for i in both]
 if not sub:return ''
 print(m,'paired',len(sub),sum(int(r['pass5']) for r in sub),statistics.mean(float(r['relative_error']) for r in sub))
 return f"{names[m]} 在相同的 {len(sub)} 题中通过 {sum(int(r['pass5']) for r in sub)} 题，平均绝对百分比误差为 {pct(statistics.mean(float(r['relative_error']) for r in sub))}。"
assert meta['stage']=='formal' and len(raw)==len(lookup)==300
bykey={(r['id'],r['method']):r for r in raw.values()}
def breakdown(m):
 rs=[r for r in rows if r['method']==m]
 ready=[r for r in rs if r['pred'] and bykey[r['id'],m]['rows'][int(r['target'])].get('status')=='recognized']
 counts=[sum(outcome(r)==k for r in rs) for k in ['通过','超出容差','缺少读数','无法匹配','执行失败']]
 print(m,'recognized',len(ready),sum(int(r['pass5']) for r in ready))
 return '<tr><th>'+names[m]+'</th>'+''.join(f'<td>{v}</td>' for v in counts)+f"<td>{sum(int(r['pass5']) for r in ready)} / {len(ready)}</td></tr>"
def correction():
 d=O/'T064裁图更正'
 path,=d.glob('*_correction')
 c=read(d/'汇总.json')
 rs={r['method']:r for r in csv.DictReader((d/'更正单题.csv').open(encoding='utf-8-sig'))}
 tr=''
 for m in names:
  r=rs[m]
  err=pct(float(r['relative_error'])) if r['relative_error'] else '—'
  tr+=f"""<tr><th>{names[m]}</th><td>{val(r['pred'] or None)}</td><td>{err}</td><td>{c[m]['valid']} / 100</td><td>{pct(c[m]['acc2'])}</td><td>{pct(c[m]['acc5'])}</td><td>{pct(c[m]['mape'])}</td></tr>"""
 folder=path.relative_to(O).as_posix()
 return f"""<h2>裁图更正对照 · T064</h2>
 <p>初次裁剪误取了 g 面板。题目指定 f 面板，二者纵轴含义不同。初次三路全部按无法匹配或执行失败计。以下单独展示按原题更正裁图的结果，其余 99 题完全沿用首次记录。两次均未按误差挑选。</p>
 <table><tr><th>方法</th><th>更正后单题读数</th><th>单题误差</th><th>更正后有效</th><th>全组 2% 内</th><th>全组 5% 内</th><th>有效项平均误差</th></tr>{tr}</table>
 <p><a href="T064.png">原裁图</a>　<a href="{folder}/T064.png">正确面板</a>　<a href="{folder}/raw.jsonl">更正输出</a>　<a href="{folder}/盲选.csv">更正盲选</a>　<a href="T064裁图更正/读图明细.csv">更正后全组 CSV</a>　<a href="T064裁图更正/汇总.json">更正后汇总</a></p>"""
notes={'T078':'Ex_7 同时有向上和向下的柱，缺少方向标签时无法唯一匹配。','T058':'B 面板上、下两组共享底部横轴，本次裁剪遗漏该轴。','T053':'A、B 面板的类别和系列重复，候选未区分面板时按无法匹配处理。','T060':'两组均有 Late，缺少温度标签时不按排列顺序猜测。','T051':'题目要求基因数量，若候选单位为百分比则不采用。','T064':'初次输入为 g 面板，正确 f 面板单独列在顶部更正对照中。','T021':'方法名称未在裁图上显示。','T040':'原图第 3 列为 Vina，对应明确标记的 panel_3。','T071':'按整图图例将灰色柱对应至 BMDMs。','T076':'上下两图共用横轴，题目指定上图。','T093':'按整图共享横轴和图例，组 1 的红柱为 F2 的 T1。','T056':'多个面板共用横轴，保留整图。','T007':'左右两侧单位不同，题目只问左侧 log(P)。'}
def card(i):
 id=i['id'];a=gold[id];ls='';flags=[];extra=''
 for m in names:
  r=lookup[id,m];q=bykey[id,m];extra+=f'<details><summary>{names[m]} · {q["tag"]} · 目标序号 {r["target"]} · {q["seconds"]} 秒</summary><pre>{esc(json.dumps(q,ensure_ascii=False,indent=2))}</pre></details>'
  status=outcome(r);flags.append(status)
  if r['target']!='X':
   rec=q['rows'][int(r['target'])];desc=' / '.join(str(rec.get(k) or '') for k in ['category','series','status'])
   if rec.get('reason'):desc+=' · '+str(rec['reason'])
  else:desc=r['error'] or f"{len(q['rows'])} 行，不能唯一匹配"
  color='#126752' if status=='通过' else '#a84d28'
  ls+=f"""<tr><th>{names[m]}</th><td>{val(r['pred'] or None)}</td><td>{pct(float(r['relative_error']) if r['relative_error'] else None)}</td><td style="color:{color}">{status}</td><td>{esc(desc)}</td></tr>"""
 return f"""<article id="{id}" data-state="{flags[0]}"><h2>{id}　<span>{esc(a['chart_type'])}　·　{esc(a['doi'])}</span></h2><p>{esc(i['question'])}</p><b>{notes.get(id,"")}</b>
 <section><a href="{id}.png"><img loading="lazy" src="{id}.png"></a><aside>
 <p><b>标准值 {val(a['gold_value'])} {esc(a['unit'])}</b>　<a href="../../01_真实读图/图片/{i['image']}">论文原图</a>　<a href="../../04_评分专用/真实源表/{a['local_source']}">源表</a></p>
 <table><tr><th>方法</th><th>读数</th><th>相对误差</th><th>5% 判定</th><th>目标 / 状态</th></tr>{ls}</table>
 {extra}<details><summary>标准答案计算依据</summary><pre>{esc(json.dumps(a.get('recipe'),ensure_ascii=False,indent=2))}</pre></details></aside></section></article>"""
doc=f'''<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ChartAudit · 100 张正式读图测试</title>
<style>body{{max-width:1320px;margin:30px auto;background:#f2f5fa;color:#16253c;padding:0 3%;font:16px/1.65 "Microsoft YaHei",sans-serif}}h1{{font-size:33px;margin:8px 0}}h2{{font-size:21px}}small,span{{font-size:14px;color:#526982}}main,article{{background:white;padding:18px 28px;margin-bottom:20px;border:1px solid #dae4f1}}article{{border-top:3px solid #22559c}}section{{display:grid;grid-template-columns:30% 1fr;gap:22px}}aside{{min-width:0;overflow:auto}}img{{max-height:300px;width:100%;object-fit:contain}}table{{border-collapse:collapse;width:100%;font-size:14px}}td,th{{text-align:left;padding:9px;border-bottom:1px solid #d6dfed}}th{{color:#204577}} article th{{min-width:90px}} article td:last-child{{min-width:145px;overflow-wrap:anywhere}}td div{{background:#286ac1;height:5px}}a{{color:#225aa0}}nav{{position:sticky;top:0;background:#f2f5fa;padding:12px 0}}button{{cursor:pointer;font:inherit;background:white;border:1px solid #b6c8df;padding:6px 14px;margin:3px}}button.active{{color:white;background:#164f95}}pre{{white-space:pre-wrap;word-break:break-word}}@media(max-width:900px){{section{{display:block}}main,article{{overflow:auto;padding:12px}}}}</style>
<small>CHARTAUDIT　/　实验验证　·　T001–T100　/　{O.name}</small><h1>科研柱状图读数对照 · 100 道正式题</h1>
<main><b>三种方法的首次运行结果</b><p>相同子图，每图一个预定目标。5% 通过率的分母固定为 100，未匹配、执行失败和无读数均未通过。平均误差只统计有效读数。</p>
<table><tr><th>方法</th><th>有效读数</th><th>2% 通过率</th><th>5% 通过率</th><th>平均绝对百分比误差</th><th>平均耗时</th></tr>{''.join(map(bar,names))}</table>
<h2>逐项核查</h2>
<table><tr><th>方法</th><th>5% 内</th><th>超过 5%</th><th>缺少读数</th><th>无法匹配</th><th>执行失败</th><th>已识别有效行中通过数 / 行数</th></tr>{''.join(map(breakdown,names))}</table>
<p>前五列互斥，合计 100。末列只看状态为 recognized 且有目标读数的题。主表也计入可唯一匹配且有数值的待复核行。展开每题的方法名可查看候选、状态与耗时。</p>
{correction()}<h2>共同有效题目</h2><p>{pair('hybrid')}{pair('vlm')} 该子集只比较读数偏差，不能代表全组准确率。</p>
<details open><summary>如何解释结果</summary><p>按类别和系列盲选候选行，未用标准数值挑选。复核标记保留在明细中。有数值且目标明确的待复核行也参与数值评分。模型使用项目 ecloud 配置（deepseek-v4.1-flash），四个并发工作线程，内部可能有重试。两条模型路径提示词不同。按题意预先裁剪子图，部分共享图例或跨面板标签可能缺失。只评估给定裁图的读数能力，结果不能外推为整篇论文自动核验准确率。未上传标准答案或源表给模型。</p></details>
<a href="审查说明.txt">命令与审查说明</a>　<a href="读图明细.csv">逐题 CSV</a>　<a href="汇总.json">统计 JSON</a>　<a href="盲选.csv">目标匹配</a>　<a href="boxes.json">裁剪坐标</a>　<a href="raw.jsonl">后端逐条输出</a>　<a href="运行日志.txt">命令日志</a>　<a href="run.json">运行配置</a>　<a href="盲选原始.csv">盲选原表</a>　<a href="评分前指纹.txt">评分前指纹</a></main>
<nav><input type="search" placeholder="按题号或题目搜索" style="padding:10px">　协同解析　{''.join('<button>'+s+'</button>' for s in ['全部','通过','超出容差','无法匹配','缺少读数','执行失败'])}</nav>
{''.join(card(i) for i in sorted((x for x in inputs if x['id'].startswith('T')),key=lambda x:x['id']))}<script>const bs=document.querySelectorAll('button');bs.forEach(b=>b.onclick=()=>{{bs.forEach(x=>x.classList.toggle('active',x===b));document.querySelectorAll('article').forEach(a=>a.hidden=b.textContent!='全部'&&a.dataset.state!=b.textContent)}});const search=document.querySelector('input');bs.forEach(b=>b.addEventListener('click',()=>{{for(const a of document.querySelectorAll('article'))a.hidden||=!a.querySelector('p').textContent.concat(a.id).toLowerCase().includes(search.value.toLowerCase().trim())}}));search.oninput=()=>document.querySelector('button.active').click();bs[0].click()</script></html>'''
(O/'正式评测.html').write_text(doc,'utf8')
