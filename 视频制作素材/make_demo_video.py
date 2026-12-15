"""Build ChartAudit demo video via jianying-editor skill and ffmpeg helpers.

All outputs are stored under 视频制作素材 and 最后提交的资料.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "视频制作素材"
FINAL = ROOT / "最后提交的资料"
SKILL = Path(os.environ.get("JY_SKILL_ROOT", r"C:\Users\zh3g\.cc-switch\skills\jianying-editor"))
FFMPEG = r"E:\software\AI\ffmpeg-n8.1-latest-win64-gpl-8.1\bin\ffmpeg.exe"
FFPROBE = r"E:\software\AI\ffmpeg-n8.1-latest-win64-gpl-8.1\bin\ffprobe.exe"
AUDIT_ID = "734d257cef82452c875ed26d8a6de48c"
BASE_URL = "http://127.0.0.1:8872"

sys.path.insert(0, str(SKILL / "scripts"))
from jy_wrapper import JyProject  # noqa: E402


def run(cmd: list[str], *, check: bool = True, cwd: Path | None = None) -> subprocess.CompletedProcess:
    print("[run]", " ".join(str(c) for c in cmd), flush=True)
    return subprocess.run(cmd, check=check, text=True, capture_output=True, cwd=str(cwd) if cwd else None)


def duration(path: Path) -> float:
    r = run([FFPROBE, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)])
    return float(r.stdout.strip())


def narration() -> list[dict]:
    """Narration segments aligned to real audit evidence and visual actions."""
    return [
        {"title": "开场", "hold": 3.0,
         "text": "大家好，这里是 ChartAudit 科研图表与源数据核验工作台。本演示使用本地运行的真实网站，现场载入一篇论文和作者提供的 Excel 源表。"},
        {"title": "载入材料", "hold": 3.0,
         "text": "核验任务已经创建。系统读取 PDF 中的图表、坐标轴和图注，同时解析源表工作表，并把论文与源表放在同一界面中。"},
        {"title": "定位证据", "hold": 3.5,
         "text": "现在定位到图 2 子图 B。左侧论文 PDF 自动跳到证据页，并高亮目标柱形；右侧源表同步定位到 Figure 2 a 工作表。"},
        {"title": "读图", "hold": 4.0,
         "text": "系统读取纵轴刻度一百、五十、零，再根据柱顶矢量位置和像素位置，独立得到读数约百分之八十点二五二与百分之八十一点七五九。"},
        {"title": "核对源表", "hold": 4.0,
         "text": "右侧原表使用 P 四到 P 一百零九，共一百零六个重复，均值为百分之八十点二八九。点击单元格可以直接回到对应的源数据区域。"},
        {"title": "给出结论", "hold": 3.5,
         "text": "在允许误差内，图上读数与源表均值一致，因此这一项标记为核验通过，并保留柱形和单元格作为可追溯证据。"},
        {"title": "待复核项", "hold": 4.0,
         "text": "其他复合图因为刻度是矢量字形，缺少可用的文字层，系统不会强行给数值，而是标记为待复核，并指出还需要的子图映射。"},
        {"title": "结尾", "hold": 3.5,
         "text": "ChartAudit 的价值在于把图、表和正文结论放在同一条证据链里：机器负责定位和计算，人负责确认歧义，最后保留可复核的记录。"},
    ]


def tts_edge(text: str, wav: Path) -> None:
    """Chinese narration via Windows SAPI, matching the existing project workflow."""
    import subprocess
    ps = (
        "Add-Type -AssemblyName System.Speech; "
        "$v=[System.Speech.Synthesis.SpeechSynthesizer]::new(); "
        "$v.SelectVoice('Microsoft Huihui Desktop'); $v.Rate=0; "
        f"$v.SetOutputToWaveFile('{wav.as_posix()}'); "
        f"$v.Speak({json.dumps(text, ensure_ascii=False)}); "
        "$v.SetOutputToNull(); $v.Dispose()"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)


def make_srt(text: str, start: float, end: float, path: Path) -> None:
    def ts(t: float) -> str:
        h = int(t // 3600); m = int(t % 3600 // 60); s = int(t % 60)
        ms = int(round((t - int(t)) * 1000))
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
    path.write_text(f"1\n{ts(start)} --> {ts(end)}\n{text}\n", encoding="utf-8")


def capture_slides(segments: list[dict]) -> list[Path]:
    """Use Playwright to capture real app states for each narration segment."""
    from playwright.sync_api import sync_playwright
    slides: list[Path] = []
    audit_url = f"{BASE_URL}/#/audit/{AUDIT_ID}"
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1600, "height": 900}, device_scale_factor=1)
        page.goto(audit_url, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(2500)
        for i, seg in enumerate(segments):
            path = OUT / f"chartaudit-slide-{i:02d}.png"
            if i == 0:
                page.goto(f"{BASE_URL}/", wait_until="networkidle", timeout=60000)
                page.wait_for_timeout(1200)
            elif i == 1:
                page.goto(audit_url, wait_until="networkidle", timeout=60000)
                page.wait_for_timeout(1500)
            elif i == 6:
                # switch to a review item to show the pending-review state
                try:
                    page.get_by_role("button", name=re.compile("待复核 6")).click(timeout=5000)
                    page.wait_for_timeout(800)
                except Exception as exc:
                    print("[warn] filter click failed:", exc)
            else:
                try:
                    page.get_by_role("button", name=re.compile("图 2 子图 B：柱高与源表数值")).click(timeout=5000)
                    page.wait_for_timeout(600)
                except Exception as exc:
                    print("[warn] finding click failed:", exc)
            page.screenshot(path=str(path))
            slides.append(path)
            print("[slide]", path, flush=True)
        browser.close()
    return slides


def build_video(slides: list[Path], segments: list[dict]) -> Path:
    """Render each still + narration into an MP4 segment, then concatenate."""
    parts: list[Path] = []
    for i, (slide, seg) in enumerate(zip(slides, segments)):
        wav = OUT / f"chartaudit-voice-{i:02d}.wav"
        srt = OUT / f"chartaudit-sub-{i:02d}.srt"
        mp4 = OUT / f"chartaudit-part-{i:02d}.mp4"
        if not wav.exists() or wav.stat().st_size < 1000:
            tts_edge(seg["text"], wav)
        d = min(duration(wav) + seg["hold"], 60.0)
        make_srt(seg["text"], 0.3, max(0.5, d - 0.5), srt)
        vf = (
            "scale=1600:900:force_original_aspect_ratio=decrease,"
            "pad=1600:900:(ow-iw)/2:(oh-ih)/2:color=white,"
            f"subtitles={srt.name}:force_style='Fontname=Microsoft YaHei,Fontsize=30,"
            "PrimaryColour=&H000000,OutlineColour=&HFFFFFF,BackColour=&HFFFFFF,"
            "BorderStyle=3,Outline=2,Shadow=0,MarginV=60',"
            "format=yuv420p"
        )
        run([
            FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
            "-loop", "1", "-framerate", "25", "-i", slide.name,
            "-i", wav.name,
            "-vf", vf,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
            "-c:a", "aac", "-b:a", "128k", "-t", f"{d:.3f}",
            "-shortest", "-movflags", "+faststart", mp4.name,
        ], cwd=OUT)
        parts.append(mp4)
    listing = OUT / "chartaudit-concat.txt"
    listing.write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
    final_name = "ChartAudit-项目演示视频-v3.mp4"
    final = FINAL / final_name
    run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "concat",
         "-safe", "0", "-i", listing.name, "-c", "copy", "-movflags", "+faststart",
         str(final)], cwd=OUT)
    print("[final]", final, final.stat().st_size, flush=True)
    return final


def build_jianying_draft(final: Path) -> dict:
    project = JyProject("ChartAudit_项目演示视频_v3", overwrite=True, width=1600, height=900)
    seg = project.add_media_safe(str(final), start_time="0s", track_name="VideoTrack")
    project.add_text_simple(
        "ChartAudit · 科研图表与源数据核验",
        start_time="0.5s", duration="4s",
        track_name="Title", font_size=12.0, color_rgb=(1, 1, 1),
        anim_in="复古打字机",
    )
    result = project.save()
    print("[draft]", json.dumps(result, ensure_ascii=False), flush=True)
    return result


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    segments = narration()
    slides = capture_slides(segments)
    final = build_video(slides, segments)
    build_jianying_draft(final)


if __name__ == "__main__":
    main()
