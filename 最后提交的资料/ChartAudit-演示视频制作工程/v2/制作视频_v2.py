import sys
sys.modules['_wmi'] = None
import platform
del sys.modules['_wmi']
import asyncio, subprocess, pathlib, os, re
import edge_tts

ROOT = pathlib.Path(__file__).resolve().parent
os.chdir(ROOT)
SOURCE = ROOT.parent.parent / '我录制的演示视频' / '2026-12-15 11-01-18.mp4'
segments = [
 (4,16,'科研论文中的图表数据如何快速核验？ChartAudit 将论文图表与原始数据连接起来。首先上传论文和配套数据表。'),
 (17,29,'系统从论文中提取图片。我们选择图二，进入子图识别流程。'),
 (29,39,'面对包含多个子图的科研图片，系统辅助拆分与识别，让核验聚焦到具体图形。'),
 (45,55,'这里选择 B 子图和柱状图类型，系统结合图形信息辅助匹配源表。'),
 (68,84,'创新点一，视觉理解与图形几何定位相结合。系统识别子图，再依据坐标轴和柱形边界读取数据。'),
 (84,98,'创新点二，关联图表和原始数据。系统逐项对比读数，展示相对误差和原始单元格位置，方便追溯复核。'),
 (104,112,'本案例六组数据均在误差范围内，结果支持导出。欢迎访问画面中的网址体验。')]

async def voice(i,text):
    for attempt in range(3):
        try:
            voice = edge_tts.Communicate(text,'zh-CN-XiaoxiaoNeural',rate='+16%',proxy='http://127.0.0.1:20808',boundary='WordBoundary')
            sub = edge_tts.SubMaker()
            with open(f'配音_{i:02}.mp3','wb') as f:
                async for part in voice.stream():
                    if part['type']=='audio': f.write(part['data'])
                    elif part['type'] in ('WordBoundary','SentenceBoundary'): sub.feed(part)
            pathlib.Path(f'配音_{i:02}.srt').write_text(sub.get_srt(),encoding='utf8')
            return
        except Exception:
            if attempt == 2: raise
            await asyncio.sleep(2)
async def main(): await asyncio.gather(*(voice(i,s[2]) for i,s in enumerate(segments)))
asyncio.run(main())

def stamp(t): return f'{int(t//3600)}:{int(t//60)%60:02}:{t%60:05.2f}'
def seconds(t):
    h,m,s=t.replace(',','.').split(':')
    return int(h)*3600+int(m)*60+float(s)

header='''[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Microsoft YaHei,23,&H00FFFFFF,&H000000FF,&H00112233,&H00112233,-1,0,0,0,100,100,0,0,1,2,0,2,80,80,10,1
Style: Feature,Microsoft YaHei,26,&H00FFFFFF,&H000000FF,&H00884416,&H00234A83,-1,0,0,0,100,100,0,0,3,9,0,7,25,20,40,1
Style: Title,Microsoft YaHei,58,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,20,20,20,1
Style: Link,Microsoft YaHei,44,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,20,20,20,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
events=[]
cursor=0
filters=[]
inputs=['ffmpeg','-y','-hide_banner','-loglevel','error','-filter_complex_threads','1','-i',str(SOURCE)]
for i,(start,end,txt) in enumerate(segments):
    dur=end-start
    inputs += ['-i',f'配音_{i:02}.mp3']
    # Most of each shot is a centered, fully visible recording. The middle of
    # selected shots moves smoothly toward the area of interest and back.
    z="1" if i not in (3,4,5) else f"1+0.15*max(0,min(1,min((on/30-2)/2,({dur}-on/30-2)/2)))"
    x="iw/2-iw/zoom/2" if i != 3 else "iw*0.58-iw/zoom/2"
    if i==3: x="iw/2-iw/zoom/2+(iw*0.08)*(zoom-1)/0.15"
    vf=f"scale=960:720,zoompan=z='{z}':x='{x}':y='ih/2-ih/zoom/2':d=1:s=884x664:fps=30,pad=1280:720:198:0:color=0x101f33,setsar=1"
    segment=pathlib.Path(f'片段_{i:02}.mp4')
    if not segment.exists() or segment.stat().st_size < 10000:
        subprocess.run(['ffmpeg','-y','-hide_banner','-loglevel','error','-threads','1','-filter_threads','1','-ss',str(start),'-t',str(dur),'-i',str(SOURCE),'-vf',vf,'-an','-c:v','libx264','-threads','1','-preset','ultrafast','-crf','19',str(segment)],check=True)
    spoken=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f'配音_{i:02}.mp3'],text=True).strip())
    if spoken > dur-.25: raise ValueError(f'配音 {i} 时长 {spoken} 超过画面 {dur}')
    filters.append(f'[{i+1}:a]asetpts=PTS-STARTPTS,adelay={int((cursor+.15)*1000)}|{int((cursor+.15)*1000)}[a{i}]')
    # Edge TTS word timestamps anchor each clause to the actual narration.
    raw=pathlib.Path(f'配音_{i:02}.srt').read_text(encoding='utf8')
    words=[]
    for block in re.split(r'\n\s*\n',raw.strip()):
        lines=block.splitlines()
        if len(lines)>=3 and '-->' in lines[1]:
            a,b=lines[1].split(' --> ')
            words.append((seconds(a),seconds(b),''.join(lines[2:])))
    chunk=[]
    for word in words:
        chunk.append(word)
        phrase=''.join(x[2] for x in chunk)
        if re.search(r'[。？！]$',phrase) or (len(phrase)>=14 and phrase.endswith('，')) or len(phrase)>=25:
            events.append(f'Dialogue: 0,{stamp(cursor+.15+chunk[0][0])},{stamp(cursor+.15+chunk[-1][1]+.12)},Sub,,0,0,0,,{phrase}')
            chunk=[]
    if chunk:
        events.append(f"Dialogue: 0,{stamp(cursor+.15+chunk[0][0])},{stamp(cursor+.15+chunk[-1][1]+.12)},Sub,,0,0,0,,{''.join(x[2] for x in chunk)}")
    if i in (4,5):
        name='创新点 01  视觉理解与几何定位' if i==4 else '创新点 02  数据核验与原始记录溯源'
        events.append(f'Dialogue: 1,{stamp(cursor+.5)},{stamp(cursor+dur-.5)},Feature,,0,0,0,,{name}')
    cursor+=dur

# A separate, entirely black ending card, with no underlying recording.
subprocess.run(['ffmpeg','-y','-hide_banner','-loglevel','error','-f','lavfi','-i','color=c=black:s=1280x720:r=30:d=7','-an','-c:v','libx264','-threads','1','-preset','ultrafast','-pix_fmt','yuv420p','片尾.mp4'],check=True)
pathlib.Path('片段列表.txt').write_text(''.join(f"file '片段_{i:02}.mp4'\n" for i in range(len(segments)))+"file '片尾.mp4'\n",encoding='utf8')
inputs=['ffmpeg','-y','-hide_banner','-loglevel','error','-filter_complex_threads','1','-f','concat','-safe','0','-i','片段列表.txt'] + sum((['-i',f'配音_{i:02}.mp3'] for i in range(len(segments))),[])
filters.append(''.join(f'[a{i}]' for i in range(len(segments)))+f'amix=inputs={len(segments)}:duration=longest:normalize=0,apad,atrim=duration={cursor+7}[audio]')
events += [f'Dialogue: 1,{stamp(cursor)},{stamp(cursor+7)},Title,,0,0,0,,{{\\pos(640,265)}}ChartAudit',
           f'Dialogue: 1,{stamp(cursor)},{stamp(cursor+7)},Link,,0,0,0,,{{\\pos(640,340)}}科研图表数据核验平台',
           f'Dialogue: 1,{stamp(cursor)},{stamp(cursor+7)},Link,,0,0,0,,{{\\pos(640,420)}}http://47.96.189.228:8872/']
pathlib.Path('字幕_v2.ass').write_text(header+'\n'.join(events)+'\n',encoding='utf-8-sig')
filters.append('[0:v]ass=字幕_v2.ass[vout]')
pathlib.Path('滤镜_v2.txt').write_text(';'.join(filters),encoding='utf8')
pathlib.Path('解说脚本_v2.txt').write_text('\n\n'.join(f'{i+1:02d} 录屏 {a}-{b} 秒\n{t}' for i,(a,b,t) in enumerate(segments))+'\n\n独立黑色片尾\nhttp://47.96.189.228:8872/\n',encoding='utf8')
subprocess.run(inputs+['-filter_complex_script','滤镜_v2.txt','-map','[vout]','-map','[audio]','-c:v','libx264','-threads','1','-preset','ultrafast','-crf','20','-pix_fmt','yuv420p','-r','30','-c:a','aac','-b:a','160k','-movflags','+faststart','ChartAudit-演示成片-v2.mp4'],check=True)
print('Finished',cursor+7)
