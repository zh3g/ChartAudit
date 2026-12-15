"""Render a full-viewport, 1080p presentation from captured page views."""
import os, pathlib, subprocess
root=pathlib.Path(__file__).resolve().parent
os.chdir(root)
durations=[12,12,10,10,16,14,8]
images=['full-start.png','cap29.png','cap29.png','panel-select.png','chart-centered.png','table-centered.png','table-centered.png']
cmd=['ffmpeg','-y','-hide_banner','-loglevel','error','-filter_complex_threads','1']
for image,duration in zip(images,durations):
    cmd += ['-loop','1','-framerate','30','-t',str(duration),'-i',str(root/'素材'/image)]
cmd += ['-f','lavfi','-t','7','-i','color=c=black:s=1920x1080:r=30']
for i in range(7): cmd += ['-i',str(root/'素材'/f'配音_{i:02}.mp3')]
filters=[]
for i in range(7):
    filters.append(f'[{i}:v]scale=1920:972:force_original_aspect_ratio=decrease:flags=lanczos,pad=1920:1080:(ow-iw)/2:0:color=0x101f33,setsar=1,format=yuv420p[v{i}]')
filters.append('[7:v]setsar=1,format=yuv420p[v7]')
filters.append(''.join(f'[v{i}]' for i in range(8))+'concat=n=8:v=1:a=0[vid]')
offset=0
for i,d in enumerate(durations):
    delay=int((offset+.15)*1000)
    filters.append(f'[{i+8}:a]asetpts=PTS-STARTPTS,adelay={delay}|{delay}[a{i}]')
    offset+=d
filters.append(''.join(f'[a{i}]' for i in range(7))+'amix=inputs=7:duration=longest:normalize=0,apad,atrim=duration=89[aout]')
filters.append('[vid]ass=字幕.ass[vout]')
pathlib.Path('滤镜.txt').write_text(';'.join(filters),encoding='utf8')
cmd += ['-filter_complex_script','滤镜.txt','-map','[vout]','-map','[aout]','-c:v','libx264','-threads','1','-preset','veryfast','-crf','16','-pix_fmt','yuv420p','-r','30','-c:a','aac','-b:a','192k','-movflags','+faststart','ChartAudit-演示视频-v3.mp4']
subprocess.run(cmd,check=True)
