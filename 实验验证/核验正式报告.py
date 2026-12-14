from pathlib import Path
import sys,hashlib,json,csv,math,re,statistics
from urllib.parse import unquote
p=Path(__file__).resolve().parent/'05_运行结果'/sys.argv[1]
def checkset(d):
 rs=list(csv.DictReader((d/'读图明细.csv').open(encoding='utf-8-sig')))
 stats=json.loads((d/'汇总.json').read_text('utf8'))
 assert len(rs)==300
 for m in ['hybrid','cv','vlm']:
  a=[r for r in rs if r['method']==m]
  assert len(a)==100 and {r['id'] for r in a}=={f'T{i:03}' for i in range(1,101)}
  errs=[abs(float(r['pred'])-float(r['gold']))/abs(float(r['gold'])) for r in a if r['pred']]
  s=stats[m]
  assert s['valid']==len(errs)
  assert (math.isclose(s['mape'],statistics.mean(errs)) if errs else s['mape'] is None)
  for k in [2,5]:assert sum(v<=k/100+1e-12 for v in errs)/100==s[f'acc{k}']
 return {(r['id'],r['method']):r for r in rs}
a=checkset(p);b=checkset(p/'T064裁图更正')
assert all(r==b[k] for k,r in a.items() if k[0]!='T064')
digest=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
for line in (p/'评分前指纹.txt').read_text('utf8').splitlines():
 h,f=line.split('  ');assert digest(p/f)==h
cfg=json.loads((p/'run.json').read_text('utf8'))
for f,h in {**cfg['files'],'执行.py':cfg['runner']}.items():assert digest(p/'代码快照'/f)==h
html=(p/'正式评测.html').read_text('utf8')
assert html.count('<article ')==100
links=re.findall(r'(?:href|src)="([^"]+)"',html)
bad=[l for l in links if not (p/unquote(l)).is_file()]
assert not bad,bad[:5]
print('核验通过，正式 300 条，更正 3 条，共检查链接',len(links))
