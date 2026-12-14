from pathlib import Path
import json,csv,hashlib,math,shutil,random,html
from PIL import Image,ImageDraw,ImageFont
from openpyxl import Workbook
D=Path(__file__).resolve().parent
A=D/'01_真实读图';B=D/'02_柱顶扰动';C=D/'03_异常溯源';K=D/'04_评分专用';P=D.parent/'数据集/zzz_test'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,a):p.write_text(json.dumps(a,ensure_ascii=False,indent=2),'utf8')
def table(p,rows):
 with p.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def read(n):return [json.loads(t) for t in (P/n).read_text('utf8').splitlines() if t.strip()]
def diagram(path,vals,labels):
 im=Image.new('RGB',(960,600),'white');g=ImageDraw.Draw(im);font=ImageFont.truetype('arial.ttf',18)
 x0=80;base=526;step=840/len(vals);points=[]
 for tick in range(0,101,20):
  y=base-tick*4.6;g.text((66,y),str(tick),anchor='rm',font=font,fill='#192338');g.line((73,y,80,y),fill='black',width=2)
 for j,v in enumerate(vals):
  x=round(x0+(j+.5)*step);y=round(base-v*4.6);half=min(52,int(step*.32))
  g.rectangle((x-half,y,x+half,base-1),fill=['#4675a9','#97b0ca','#6f9b98'][j%3],outline='black',width=2)
  if len(vals)>8:
   g.line((x,y-15,x,y+15),fill='black',width=2)
   for h in [-15,15]:g.line((x-5,y+h,x+5,y+h),fill='black',width=2)
  g.text((x,548),labels[j],anchor='mm',font=font,fill='black');points.append(dict(x=x,y=y,baseline=base))
 g.line((80,66,80,base,921,base),fill='black',width=2);im.save(path);return points
if __name__=='__main__':
 if (K/'冻结清单.json').exists():raise SystemExit('材料已冻结，禁止覆盖。')
 for folder in [A/'图片',A/'预览',B,C/'源表',C/'图片',K/'真实源表',D/'05_运行结果']:folder.mkdir(parents=True,exist_ok=True)
 inputs=read('model_inputs.jsonl');answers={x['question_id']:x for x in read('answer_key.jsonl')}
 skip={x['question_id'] for x in read('predictions.jsonl')}
 skip_files={'271171','432002','486602','514622','533581','538578','543169','546683','550661','550951','617125','661373','673995','611953','613419','674843','628873','653481'}
 pool=sorted(inputs,key=lambda r:hashlib.sha256(('ChartAudit-20261214-v1/'+r['question_id']).encode()).digest())
 used=set();seen=set();items=[];gold={};rows=[];cards=[]
 for code,kind,num in [('P','bar',20),('T','bar',100),('L','line',20)]:
  i=0
  for x in pool:
   if i==num:break
   q=x['question_id'];a=answers[q];f=P/x['image'];t=P/a['source_table']
   if x['chart_type']!=kind or q in skip or a['paper_id'] in used or f.name.split('_')[-2].split('v')[0] in skip_files:continue
   if not f.is_file() or not t.is_file() or not t.stat().st_size or not a['gold_value'] or not math.isfinite(float(a['gold_value'])):continue
   digest=sha(f)
   if digest in seen:continue
   seen.add(digest);used.add(a['paper_id']);i+=1;id=code+str(i).zfill(3)
   img=A/'图片'/(id+f.suffix);tab=K/'真实源表'/(id+t.suffix);shutil.copyfile(f,img);shutil.copyfile(t,tab)
   with Image.open(img) as im:
    w,h=im.size;im.thumbnail((460,310));im.convert('RGB').save(A/'预览'/(id+'.jpg'),quality=88)
   it=dict(id=id,image=img.name,question=x['question'],width=w,height=h,sha256=digest)
   items.append(it);gold[id]=dict(a,local_source=tab.name,source_sha256=sha(tab))
   rows.append(dict(编号=id,图形=kind,论文DOI=a['doi'],原图=f.name,源表=t.name,核验问题=x['question']))
   cards.append(f'<article class="{code}"><a href="01_真实读图/图片/{img.name}"><img loading="lazy" src="01_真实读图/预览/{id}.jpg"></a><h3>{id} · {kind}</h3><p>{html.escape(x["question"])}</p><small>{html.escape(a["doi"])} · {w} × {h}</small></article>')
  assert i==num,(code,i)
 save(A/'任务.json',items);save(K/'真实答案.json',gold);table(A/'索引.csv',rows)
 r=random.Random(20261214)
 jitter={}
 for j in (1,2):
  values=r.sample(range(12,95),26);name=f'J{j}.png';jitter[name]=diagram(B/name,values,[str(k+1) for k in range(26)])
 save(B/'标注.json',jitter)
 cases=[];key={};overview=[]
 for j in range(20):
  id=f'S{j+1:02}';values=r.sample(range(12,92,5),4);labels=list('ABCD')
  diagram(C/'图片'/(id+'.png'),values,labels)
  ix=r.randrange(4);other=(ix+1)%4
  points=[dict(category=l,value=v) for l,v in zip(labels,values)]
  for kind in ['正常','数值偏移','缺失','组间互换','倍率错误']:
   data=values.copy()
   if kind=='数值偏移':data[ix]=round(data[ix]*[.8,1.2][j%2],4)
   if kind=='缺失':data[ix]=None
   if kind=='组间互换':data[ix],data[other]=data[other],data[ix]
   if kind=='倍率错误':data[ix]*=10
   name=hashlib.sha256(f'CA-{j}-{kind}'.encode()).hexdigest()[:10]
   book=Workbook();ws=book.active;ws.title='Data';ws.append(['group','value'])
   for l,v in zip(labels,data):ws.append([l,v])
   book.save(C/'源表'/(name+'.xlsx'))
   cases.append(dict(id=name,base=id,chart=dict(points=points)))
   key[name]=dict(kind=kind,cells=[f'B{k+2}' for k in range(4) if data[k]!=values[k]])
   overview.append(dict(编号=name,基础图=id,场景=kind,变更单元格=','.join(key[name]['cells'])))
 r.shuffle(cases);save(C/'任务.json',cases);save(K/'异常答案.json',key);table(K/'异常设计.csv',overview)
 (D/'审查入口.html').write_text((D/'模板.html').read_text('utf8').replace('<!--cards-->',''.join(cards)),'utf8')
 save(K/'冻结清单.json',{f.relative_to(D).as_posix():sha(f) for base in (A,B,C,K) for f in sorted(base.rglob('*')) if f.is_file() and f.name!='冻结清单.json'})
 print('staged:',len(items),len(key),'papers',len(used))
