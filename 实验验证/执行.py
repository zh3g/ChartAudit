import csv,json,hashlib,sys,io,time,random,argparse,math,statistics,os
from pathlib import Path
from datetime import datetime
D=Path(__file__).resolve().parent
A=D/'01_真实读图';B=D/'02_柱顶扰动';C=D/'03_异常溯源';K=D/'04_评分专用';O=D/'05_运行结果'
def load(p):return json.loads(p.read_text('utf8'))
def write(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False),'utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def table(p,rs):
 with p.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
def record(out,obj):
 with (out/'raw.jsonl').open('a',encoding='utf8') as f:
  f.write(json.dumps(obj,ensure_ascii=False,default=str)+'\n');f.flush();os.fsync(f.fileno())
def start(kind):
 out=O/(datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'_'+kind)
 out.mkdir(parents=True,exist_ok=False)
 write(out/'run.json',dict(stage=kind,manifest=sha(K/'冻结清单.json'),runner=sha(Path(__file__)),provider=args.provider,files={p.name:sha(p) for p in (D.parent/'backend/chart_upload.py',D.parent/'backend/cwh_reader/chart_reader.py',D.parent/'backend/cwh_integration.py',D.parent/'backend/app.py')}))
 print(out,flush=True);return out
def read_images(prefix):
 from PIL import Image
 import run_local; run_local.load_model_key()
 from backend import chart_upload as ca,providers,vlm_chart_reader,cwh_integration
 if not args.provider or not providers.get_config(args.provider):raise SystemExit('明确指定已配置的同一模型供应商 --provider')
 tasks=[r for r in load(A/'任务.json') if r['id'].startswith(prefix)]
 if not (D/'boxes.json').exists():raise SystemExit('请先冻结子图范围 boxes.json')
 boxes=load(D/'boxes.json')
 for r in tasks:
  x,y,u,v=boxes.get(r['id'],[-1]*4)
  if not (0<=x<u<=r['width'] and 0<=y<v<=r['height']):raise SystemExit('缺少有效框选 '+r['id'])
 out=start(args.stage);write(out/'boxes.json',{r['id']:boxes[r['id']] for r in tasks})
 labels=[];methods={};rng=random.Random(20261214)
 jobs=[]
 for r in tasks:
  id=r['id'];buf=io.BytesIO()
  with Image.open(A/'图片'/r['image']) as im:im.crop(tuple(boxes[id])).convert('RGB').save(buf,'PNG')
  blob=vlm_chart_reader._safe_image_png(buf.getvalue());(out/(id+'.png')).write_bytes(blob)
  order=['vlm','cv','hybrid'];rng.shuffle(order)
  for j,m in enumerate(order):
   tag=id+'-'+str(j+1);methods[tag]=m;jobs.append((tag,id,m,blob,r))
 from concurrent.futures import ThreadPoolExecutor
 import threading
 lock=threading.Lock()
 def work(job):
   tag,id,m,blob,r=job
   t=time.monotonic();err='';rows=[]
   try:
    if m=='cv':
     result,names,unit,series,_=ca.read_chart(blob);rows=ca._chart_rows(result,names,series)
     for row in rows:row['unit']=unit
    elif m=='vlm':
     rows=ca._chart_rows_from_vlm(vlm_chart_reader.read_chart(blob,chart_id=id,provider_id=args.provider))
    else:rows=cwh_integration.read_crop(blob,id,provider_id=args.provider)[0]
   except Exception as e:err=type(e).__name__+':'+str(getattr(e,'code',''))
   duration=round(time.monotonic()-t,3)
   masked=[dict(index=k,category=a.get('category'),series=a.get('series'),unit=a.get('unit'),status=a.get('status')) for k,a in enumerate(rows)]
   with lock:
    record(out,dict(tag=tag,id=id,method=m,seconds=duration,rows=rows,error=err))
    labels.append(dict(tag=tag,question=r['question'],candidates=json.dumps(masked,ensure_ascii=False),index='X' if not rows else ''))
    table(out/'盲选.csv',labels);print(tag,err or '已记录',flush=True)
 with ThreadPoolExecutor(max_workers=4) as pool:
  list(pool.map(work,jobs))
 write(out/'完成.json',methods)
def jitter():
 import numpy as np
 from PIL import Image
 from backend.cwh_reader.chart_reader import _detect_bar_top_y
 out=start(args.stage);rng=random.Random(42);data=[]
 for n,points in load(B/'标注.json').items():
  arr=np.asarray(Image.open(B/n).convert('RGB'))[:,:,::-1].copy()
  for j in range(10):
   for k,pt in enumerate(points):
    x=pt['x']+rng.randint(-5,5);y=pt['y']+rng.randint(-5,5)
    try:pred=_detect_bar_top_y(arr,x,pt['baseline'],y);error=''
    except Exception as e:pred=None;error=type(e).__name__
    row=dict(image=n,round=j+1,bar=k+1,x=x,initial=y,gold=pt['y'],refined=pred,before=int(abs(y-pt['y'])<=1.5),after=int(pred is not None and abs(pred-pt['y'])<=1.5),error=error)
    data.append(row);record(out,row)
 table(out/'扰动明细.csv',data)
 write(out/'汇总.json',{n:{k:statistics.mean(r[k] for r in data if r['image']==n) for k in ['before','after']} for n in load(B/'标注.json')})
def audit():
 import requests
 out=start(args.stage);session=requests.Session();session.trust_env=False
 for case in load(C/'任务.json'):
  n=case['id'];payload=dict(sheet='Data',header_row='1',category_column='A',value_column='B',tolerance='0.1',chart=json.dumps(case['chart']))
  t=time.monotonic();error='';rows=[]
  try:
   resp=session.post(f'http://127.0.0.1:{args.port}/api/chart-upload/general/compare',data=payload,files={'source':('source.xlsx',(C/'源表'/(n+'.xlsx')).read_bytes())},timeout=60,allow_redirects=False)
   resp.raise_for_status();rows=resp.json()['rows']
  except Exception as e:error=type(e).__name__
  record(out,dict(id=n,seconds=round(time.monotonic()-t,3),rows=rows,error=error))
 write(out/'完成.json',dict(n=100))
if __name__=='__main__':
 parser=argparse.ArgumentParser(description='默认不执行。预实验和正式读图可能产生模型费用。')
 parser.add_argument('stage',choices=['pilot','formal','jitter','audit']);parser.add_argument('--provider');parser.add_argument('--port',type=int,default=8874);parser.add_argument('--approved',action='store_true')
 args=parser.parse_args()
 if not args.approved:raise SystemExit('尚未放行，不执行测试。')
 for f,h in load(K/'冻结清单.json').items():
  if sha(D/f)!=h:raise SystemExit('文件变更 '+f)
 sys.path.insert(0,str(D.parent))
 if args.stage=='audit':audit()
 elif args.stage=='jitter':jitter()
 else:read_images('P' if args.stage=='pilot' else 'T')
