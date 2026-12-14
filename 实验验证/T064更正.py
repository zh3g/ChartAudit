from pathlib import Path
import sys, argparse, json
import 执行 as run
from PIL import Image
sys.path.insert(0,str(run.D.parent))
p=run.O/sys.argv[1]
assert p.resolve().parent==run.O.resolve() and p.name.endswith('_formal')
for f,h in run.load(run.K/'冻结清单.json').items():
 if run.sha(run.D/f)!=h:raise SystemExit(f)
task=next(x for x in run.load(run.A/'任务.json') if x['id']=='T064')
w,h=task['width'],task['height']
box=[round(w*.55),round(h*.24),round(w*.77),round(h*.64)]
if '--approved' not in sys.argv:raise SystemExit('需要 --approved')
run.O=p/'T064裁图更正'
run.O.mkdir(exist_ok=False)
run.write(run.O/'更正说明.json',dict(id='T064',reason='题目指定 f 面板，初始裁剪误选 g。更正只依据原图标题和面板号，独立于原运行。',before=run.load(p/'boxes.json')['T064'],after=box))
load=run.load
def subset(path):
 if path==run.A/'任务.json':return [task]
 if path==run.D/'boxes.json':return {'T064':box}
 return load(path)
run.load=subset
run.args=argparse.Namespace(stage='correction',provider='ecloud')
run.read_images('T')
