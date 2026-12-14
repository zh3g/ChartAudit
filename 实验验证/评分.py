"""只对明确指定的已完成运行评分。"""
from 执行 import D,O,K,load,write,table,sha
import json,math,statistics,csv,sys
def ratio(a,b):return a/b if b else None
def readout(out,raw,stage):
 gold=load(K/'真实答案.json')
 with (out/'盲选.csv').open(encoding='utf-8-sig') as f:sel={r['tag']:r['index'].strip().upper() for r in csv.DictReader(f)}
 ids={k for k in gold if k.startswith('P' if stage=='pilot' else 'T')}
 expected={(i,m) for i in ids for m in ['cv','vlm','hybrid']}
 if len(raw)!=len(expected) or {(r['id'],r['method']) for r in raw}!=expected:raise SystemExit('缺失或重复的任务')
 rows=[]
 for r in raw:
  idx=sel[r['tag']];a=gold[r['id']];pred=None;err=None
  if idx!='X':
   if not idx.isdigit() or int(idx)>=len(r['rows']):raise SystemExit('请先在盲选表确认序号或 X '+r['tag'])
   try:
    v=float(r['rows'][int(idx)]['chart_value'])
    if math.isfinite(v):pred=v;err=abs(v-float(a['gold_value']))/abs(float(a['gold_value']))
   except (ValueError,TypeError,KeyError):pass
  rows.append(dict(id=r['id'],method=r['method'],target=idx,unit=a['unit'],gold=a['gold_value'],pred=pred,relative_error=err,pass2=int(err is not None and err<=.02+1e-12),pass5=int(err is not None and err<=.05+1e-12),seconds=r['seconds'],error=r['error']))
 result={}
 for m in ['cv','vlm','hybrid']:
  rs=[x for x in rows if x['method']==m];es=[x['relative_error'] for x in rs if x['relative_error'] is not None]
  result[m]=dict(N=len(rs),valid=len(es),valid_rate=len(es)/len(rs),acc2=statistics.mean(x['pass2'] for x in rs),acc5=statistics.mean(x['pass5'] for x in rs),mape=statistics.mean(es) if es else None,mean_seconds=statistics.mean(x['seconds'] for x in rs))
 table(out/'读图明细.csv',rows);write(out/'汇总.json',result)
def audit(out,raw):
 key=load(K/'异常答案.json');rows=[]
 if len(raw)!=len(key) or {r['id'] for r in raw}!=set(key):raise SystemExit('任务不完整')
 for r in raw:
  g=key[r['id']];k=g['kind'];truth={'正常':'一致','缺失':'待确认'}.get(k,'差异')
  q=r['rows'];statuses=[x['status'] for x in q]
  if len(q)!=4 or r['error']:pred='失败'
  elif '待确认' in statuses:pred='待确认'
  elif '差异' in statuses:pred='差异'
  elif set(statuses)=={'符合'}:pred='一致'
  else:pred='失败'
  cells=sorted(str(x.get('source_cell')) for x in q if x['status']!='符合')
  rows.append(dict(id=r['id'],kind=k,truth=truth,pred=pred,correct=int(pred==truth),expected_cells=','.join(g['cells']),found_cells=','.join(cells),localized=int(pred==truth and cells==g['cells']),error=r['error']))
 table(out/'异常明细.csv',rows)
 binary=[x for x in rows if x['truth']!='待确认']
 tp=sum(r['truth']==r['pred']=='差异' for r in binary)
 fp=sum(r['truth']=='一致' and r['pred']=='差异' for r in binary)
 fn=sum(r['truth']=='差异' and r['pred']!='差异' for r in binary)
 stats={}
 for k in sorted({r['kind'] for r in rows}):
  rs=[r for r in rows if r['kind']==k]
  stats[k]=dict(n=len(rs),correct=sum(r['correct'] for r in rs),rate=statistics.mean(r['correct'] for r in rs))
 write(out/'汇总.json',dict(groups=stats,accuracy=statistics.mean(r['correct'] for r in rows),precision=ratio(tp,tp+fp),recall=ratio(tp,tp+fn),f1=ratio(2*tp,2*tp+fp+fn),false_alarm=ratio(fp,stats['正常']['n']),review_missing=stats['缺失']['rate'],exact_localization=statistics.mean(r['localized'] for r in rows if r['truth']!='一致'),failed=sum(r['pred']=='失败' for r in rows)))
if __name__=='__main__':
 if len(sys.argv)!=2:raise SystemExit('请指定一次已完成的运行目录名')
 out=O/sys.argv[1]
 if out.resolve().parent!=O.resolve() or not (out/'完成.json').exists():raise SystemExit('未完成或路径无效')
 cfg=load(out/'run.json')
 if cfg['manifest']!=sha(K/'冻结清单.json'):raise SystemExit('样本版本不一致')
 for file,h in load(K/'冻结清单.json').items():
  if file.startswith('04_评分专用/') and not file.startswith('04_评分专用/真实源表/') and sha(D/file)!=h:raise SystemExit('答案已变更')
 if (out/'汇总.json').exists():raise SystemExit('已有评分，保留原记录')
 raw=[json.loads(l) for l in (out/'raw.jsonl').read_text('utf8').splitlines()]
 if cfg['stage']=='audit':audit(out,raw)
 else:readout(out,raw,cfg['stage'])
