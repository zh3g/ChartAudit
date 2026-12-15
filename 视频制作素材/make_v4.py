"""Edit the real UI screen recording into a concise v4 with small bottom subtitles.

The source is a genuine Playwright screen recording of live ChartAudit
operations (upload -> verify -> select findings -> PDF/source evidence).
We trim long waiting gaps, add Chinese narration and small bottom SRT
subtitles, and write the final MP4 to 最后提交的资料.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

D = Path(__file__).resolve().parent
ROOT = D.parent
FINAL = ROOT / "最后提交的资料"
FFMPEG = r"E:\software\AI\ffmpeg-n8.1-latest-win64-gpl-8.1\bin\ffmpeg.exe"
FFPROBE = r"E:\software\AI\ffmpeg-n8.1-latest-win64-gpl-8.1\bin\ffprobe.exe"
SRC = D / "chartaudit-real-ui.webm"

# Concise cut list from the real 54s recording (start, end, subtitle, voice text).
# Segments cover: home -> upload PDF -> attach source -> submit -> results
# -> select review finding -> select pass finding -> PDF evidence
# -> source evidence -> locate region -> sheet tab -> review filter.
SEGMENTS = [
    (0.0, 6.0, "打开 ChartAudit，准备新建核验", "打开 ChartAudit 科研图表与源数据核验工作台。"),
    (6.0, 9.5, "选择论文 PDF 文件", "首先选择论文 PDF：Rudgalvyte 等人发表在 eLife 的论文。"),
    (9.5, 13.0, "附加作者提供的 Excel 源表", "接着附加作者提供的 Excel 源表，里面包含 Figure 2 a、b、c 三个工作表。"),
    (13.0, 17.0, "点击开始三方核验并提交", "点击开始三方核验，系统开始读取论文、图表、正文和源表。"),
    (36.0, 41.0, "核验完成，逐项列出 7 条结果", "核验完成，结果列表逐项显示：1 项通过，6 项待复核。"),
    (41.0, 45.0, "选择待复核项，查看缺失映射说明", "点击待复核项，系统说明复合图缺少子图映射，因此不强行给出数值。"),
    (45.0, 47.5, "选择核验通过的柱高与源表数值项", "点击核验通过项，查看图 2 子图 B 的柱高与源表数值比对。"),
    (47.5, 49.5, "定位 PDF 第 6 页柱形证据", "点击证据，左侧 PDF 跳到第 6 页，高亮对应的柱形。"),
    (49.5, 51.5, "定位源表 Figure 2a 的 P4:P109 单元格", "右侧源表同步定位到 Figure 2 a 的 P 四到 P 一百零九单元格。"),
    (51.5, 54.0, "切换工作表并查看待复核筛选", "切换工作表并筛选待复核项，完成一次可追溯的三方核验。"),
]


def run(cmd: list[str], *, cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess:
    print("[run]", " ".join(str(c) for c in cmd[:6]), "...", flush=True)
    return subprocess.run(cmd, check=check, text=True, capture_output=True, cwd=str(cwd) if cwd else None)


def probe(path: Path) -> float:
    r = run([FFPROBE, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)])
    return float(r.stdout.strip())


def srt_time(t: float) -> str:
    h = int(t // 3600); m = int(t % 3600 // 60); s = int(t % 60)
    ms = int(round((t - int(t)) * 1000))
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def tts(text: str, out: Path) -> None:
    ps = (
        "Add-Type -AssemblyName System.Speech; "
        "$v=[System.Speech.Synthesis.SpeechSynthesizer]::new(); "
        "$v.SelectVoice('Microsoft Huihui Desktop'); $v.Rate=0; "
        f"$v.SetOutputToWaveFile('{out.as_posix()}'); "
        f"$v.Speak({json.dumps(text, ensure_ascii=False)}); "
        "$v.SetOutputToNull(); $v.Dispose()"
    )
    run(["powershell", "-NoProfile", "-Command", ps])


def main() -> None:
    D.mkdir(parents=True, exist_ok=True)
    parts: list[Path] = []
    for i, (start, end, subtitle, speech) in enumerate(SEGMENTS):
        dur = end - start
        wav = D / f"v4-voice-{i:02d}.wav"
        srt = D / f"v4-sub-{i:02d}.srt"
        mp4 = D / f"v4-part-{i:02d}.mp4"
        tts(speech, wav)
        srt.write_text(
            f"1\n{srt_time(0.15)} --> {srt_time(max(0.4, dur - 0.2))}\n{subtitle}\n",
            encoding="utf-8",
        )
        # Small bottom subtitles via libass: fontsize 14, MarginV 24, semi-transparent box.
        vf = (
            "scale=1600:900:force_original_aspect_ratio=decrease,"
            "pad=1600:900:(ow-iw)/2:(oh-ih)/2:color=white,"
            f"subtitles={srt.name}:force_style='Fontname=Microsoft YaHei,Fontsize=14,"
            "PrimaryColour=&H101010,BackColour=&HFFFFFF,BorderStyle=3,Outline=1,"
            "Shadow=0,MarginV=24,Alignment=2',format=yuv420p"
        )
        run([
            FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
            "-ss", str(start), "-i", SRC.name,
            "-i", wav.name,
            "-t", f"{dur:.3f}",
            "-vf", vf,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
            "-c:a", "aac", "-b:a", "128k",
            "-shortest", "-movflags", "+faststart", mp4.name,
        ], cwd=D)
        parts.append(mp4)
        print(f"[part {i:02d}] {dur:.1f}s -> {mp4.name}", flush=True)

    listing = D / "v4-concat.txt"
    listing.write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
    out_name = "ChartAudit-项目演示视频-v4.mp4"
    out = FINAL / out_name
    run([
        FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
        "-f", "concat", "-safe", "0", "-i", listing.name,
        "-c", "copy", "-movflags", "+faststart", str(out),
    ], cwd=D)
    print("[final]", out, out.stat().st_size, "duration", probe(out), flush=True)


if __name__ == "__main__":
    main()
