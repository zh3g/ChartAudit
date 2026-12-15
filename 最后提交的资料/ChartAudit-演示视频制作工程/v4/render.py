from voice import *
import wave
asyncio.run(main())
clips=[(1.5,14.5),(18,31),(42,53),(55,60),(68,97),(100.5,104.5),(106.7,109.7)]
src=P('../../我录制的演示视频/2026-12-15 11-01-18.mp4')
def tm(t):
 return f'{int(t//3600)}:{int(t//60)%60:02}:{t%60:05.2f}'
ass="""[Script Info]
ScriptType: v4.00+
PlayResX: 2048
PlayResY: 1664
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,Microsoft YaHei,54,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,20,20,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
def title(t,e,s,y=1600,size=54):
 global ass
 ass+=rf'Dialogue: 0,{tm(t)},{tm(e)},Main,,0,0,0,,{{\pos(1024,{y})\fs{size}}}{s}'+'\n'
track=bytearray(90*48000)
for i,(start,s) in enumerate(lines):
 t=float(start)
 stop=float(lines[i+1][0]) if i+1<len(lines) else 90
 speed=max(1,P(name(s)).stat().st_size/6000/(stop-t-.16))
 audio=sp.check_output(['ffmpeg','-v','error','-i',name(s),'-af',f'atempo={speed}', '-ar','24000','-ac','1','-f','s16le','-'])
 a=round(t*24000)*2
 assert a+len(audio)<stop*48000
 track[a:a+len(audio)]=audio
 end=min(stop-.04,t+len(audio)/48000+.18)
 if i==len(lines)-1:
  title(t,85.1,'GitHub 上还提供面向智能体的',1460)
  title(85.1,end,'CLI、Skills 和 MCP，支持直接调用项目能力。',1460)
 else:title(t,end,s,1460 if t>=78 else 1600)
with wave.open('旁白.wav','wb') as f:
 f.setparams((1,2,24000,0,'NONE',''));f.writeframes(track)
title(78,90,'ChartAudit',605,128)
title(78,90,'科研图表数据核验平台',765,66)
title(78,90,'http://47.96.189.228:8872/',972,84)
P('字幕.ass').write_text(ass,encoding='utf-8-sig')
sel='+'.join(f'between(n,{int(a*30)},{int(b*30)-1})' for a,b in clips)
vf=f"select='{sel}',setpts=N/(30*TB),pad=2048:1664:0:0:color=0x0C1B32,tpad=stop=360:stop_mode=add:color=black,ass=字幕.ass"
sp.run(['ffmpeg','-y','-v','error','-threads','2','-filter_threads','2','-i',str(src),'-i','旁白.wav','-map','0:v','-map','1:a','-vf',vf,'-c:v','libx264','-threads','4','-crf','14','-preset','veryfast','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-movflags','+faststart','ChartAudit-v4.mp4'],check=True)

