import sys
sys.modules['_wmi'] = None
import platform
del sys.modules['_wmi']
import asyncio, subprocess, pathlib, os
import edge_tts

ROOT = pathlib.Path(__file__).resolve().parent
SOURCE = ROOT.parent / '我录制的演示视频' / '2026-12-15 11-01-18.mp4'
os.chdir(ROOT)
segments = [
 (4,16,'科研论文中的图表数据如何快速核验？ChartAudit 将论文图表与原始数据连接起来。首先上传论文和配套数据表。'),
 (17,29,'系统从论文中提取图片。我们选择图二，进入子图识别流程。'),
 (29,39,'面对包含多个子图的科研图片，系统辅助拆分与识别，让核验聚焦到具体图形。'),
 (45,55,'这里选择 B 子图和柱状图类型，系统结合图形信息辅助匹配源表。'),
 (68,84,'创新点之一是结合视觉理解与图形几何定位，识别柱顶和坐标轴，生成可检查的图表读数。'),
 (84,98,'另一个创新点是将图读结果与源表复算值逐项对齐，展示相对误差和原始单元格位置，方便追溯复核。'),
 (104,112,'本案例六组数据均在误差范围内。结果可导出。欢迎访问画面中的网址体验。')]

async def voice(i, text):
    for attempt in range(3):
        try:
            await edge_tts.Communicate(text,'zh-CN-XiaoxiaoNeural',rate='+10%',proxy='http://127.0.0.1:20808').save(f'voice_{i:02}.mp3')
            return
        except Exception:
            if attempt == 2: raise
            await asyncio.sleep(2)

async def main():
    await asyncio.gather(*(voice(i,s[2]) for i,s in enumerate(segments)))
asyncio.run(main())

def stamp(t):
    return f'{int(t//3600):d}:{int(t//60)%60:02}:{t%60:05.2f}'

header='''[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 960
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Microsoft YaHei,30,&H00FFFFFF,&H000000FF,&H00112742,&HAA112742,-1,0,0,0,100,100,0,0,3,6,0,2,50,50,45,1
Style: Banner,Microsoft YaHei,25,&H00FFFFFF,&H000000FF,&H00A3550F,&H00224C95,-1,0,0,0,100,100,0,0,3,9,0,8,20,20,20,1
Style: Url,Microsoft YaHei,36,&H00FFFFFF,&H000000FF,&H0013427E,&HD0112A4A,-1,0,0,0,100,100,0,0,3,12,0,5,20,20,20,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
events=[]
cursor=0
filters=[]
inputs=['ffmpeg','-y','-hide_banner','-loglevel','error','-i',str(SOURCE)]
for i,(start,end,txt) in enumerate(segments):
    dur=end-start
    inputs += ['-i',f'voice_{i:02}.mp3']
    filters.append(f'[0:v]trim=start={start}:end={end},setpts=PTS-STARTPTS,scale=1280:960,setsar=1[v{i}]')
    filters.append(f'[{i+1}:a]atrim=duration={dur-0.25},asetpts=PTS-STARTPTS,adelay={int((cursor+.2)*1000)}|{int((cursor+.2)*1000)}[a{i}]')
    chunks=[]
    tmp=''
    for ch in txt:
        tmp+=ch
        if ch in '。？！' or (ch=='，' and len(tmp)>=13):
            chunks.append(tmp.strip())
            tmp=''
    if tmp: chunks.append(tmp)
    lens=sum(map(len,chunks))
    spoken=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f'voice_{i:02}.mp3'],text=True).strip())
    offset=0
    for c in chunks:
        duration=min(dur-.5, spoken)*len(c)/lens
        events.append(f'Dialogue: 0,{stamp(cursor+.2+offset)},{stamp(cursor+.2+offset+duration)},Sub,,0,0,0,,{c}')
        offset+=duration
    cursor+=dur
filters.append(''.join(f'[v{i}]' for i in range(len(segments)))+f'concat=n={len(segments)}:v=1:a=0[video]')
filters.append(''.join(f'[a{i}]' for i in range(len(segments)))+f'amix=inputs={len(segments)}:duration=longest:normalize=0,apad,atrim=duration={cursor}[audio]')
events.append(f'Dialogue: 0,{stamp(0)},{stamp(cursor)},Banner,,0,0,0,,ChartAudit  科研图表数据核验')
events.append(f'Dialogue: 1,{stamp(cursor-7.5)},{stamp(cursor-.3)},Url,,0,0,0,,访问网址  http://47.96.189.228:8872/')
pathlib.Path('字幕.ass').write_text(header+'\n'.join(events)+'\n',encoding='utf-8-sig')
filters.append('[video]ass=字幕.ass[vout]')
pathlib.Path('滤镜.txt').write_text(';'.join(filters),encoding='utf-8')
subprocess.run(inputs+['-filter_complex_script','滤镜.txt','-map','[vout]','-map','[audio]','-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-r','30','-c:a','aac','-b:a','160k','-movflags','+faststart','ChartAudit-演示成片.mp4'],check=True)
print('Finished',cursor)
