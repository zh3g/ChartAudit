import sys
sys.modules['_wmi']=None
import platform
import asyncio,edge_tts,subprocess as sp,hashlib,os
from pathlib import Path as P
os.chdir(P(__file__).parent)
lines=[x.split(' ',1) for x in P('解说.txt').read_text(encoding='utf-8-sig').splitlines()]
def name(s):return hashlib.sha1(s.encode()).hexdigest()[:10]+'.mp3'
async def speak(i,s):
 p=P(name(s))
 if not p.exists():
  async with sem:
   for k in range(4):
    try:
     await edge_tts.Communicate(s.replace('CLI','C L I').replace('MCP','M C P').replace('ChartAudit','Chart Audit'),'zh-CN-XiaoxiaoNeural',rate='+6%',proxy='http://127.0.0.1:20808').save('tmp'+str(i)+'.mp3')
     P('tmp'+str(i)+'.mp3').replace(p)
     break
    except Exception:
     if k==3:raise
     await asyncio.sleep(1)
async def main():
 global sem
 sem=asyncio.Semaphore(4)
 await asyncio.gather(*(speak(i,s) for i,(_,s) in enumerate(lines)))
if __name__=='__main__':asyncio.run(main())
