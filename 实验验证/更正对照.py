from pathlib import Path
import csv,json,sys
from 执行 import O,load,table,write,sha
from 评分 import readout
root=O/sys.argv[1]
assert root.resolve().parent==O.resolve() and (root/'汇总.json').exists()
dest=root/'T064裁图更正'
sub,=dest.glob('*_correction')
def records(p):
 return [json.loads(x) for x in (p/'raw.jsonl').read_text('utf8').splitlines()]
def choices(p):
 return list(csv.DictReader((p/'盲选.csv').open(encoding='utf-8-sig')))
assert len(records(sub))==3 and all(r['id']=='T064' for r in records(sub))
assert all(r['index']=='4' for r in choices(sub)) and all(r['index']=='X' for r in choices(root) if r['tag'].startswith('T064'))
assert not (dest/'汇总.json').exists()
data=[r for r in records(root) if r['id']!='T064']+records(sub)
selected=[r for r in choices(root) if not r['tag'].startswith('T064')]+choices(sub)
table(dest/'盲选.csv',selected)
write(dest/'合并依据.json',{str(f.relative_to(root)):sha(f) for p in (root,sub) for f in (p/'raw.jsonl',p/'盲选.csv',p/'boxes.json')})
readout(dest,data,'formal')
table(dest/'更正单题.csv',[r for r in csv.DictReader((dest/'读图明细.csv').open(encoding='utf-8-sig')) if r['id']=='T064'])
