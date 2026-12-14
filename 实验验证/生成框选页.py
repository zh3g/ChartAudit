"""只准备索引，不调用任何模型。"""
import json,html
from pathlib import Path
D=Path(__file__).resolve().parent
data=json.loads((D/'01_真实读图/任务.json').read_text('utf8'))[:120]
template=(D/'框选模板.html').read_text('utf8')
(D/'子图框选.html').write_text(template.replace('/*DATA*/',json.dumps(data,ensure_ascii=False).replace('<','\\u003c')),'utf8')
