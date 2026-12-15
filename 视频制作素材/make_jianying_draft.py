"""Create the Jianying draft for the ChartAudit demo video.

Workaround: pyJianYingDraft calls platform.system(), which hangs on a WMI
query on this host. Patch platform.system() to a constant before import.
"""
from __future__ import annotations

import json
import os
import platform
from pathlib import Path

platform.system = lambda: "Windows"  # noqa: E731 - avoid WMI hang

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "视频制作素材"
FINAL = ROOT / "最后提交的资料"
SKILL = Path(os.environ.get("JY_SKILL_ROOT", r"C:\Users\zh3g\.cc-switch\skills\jianying-editor"))
VIDEO = FINAL / "ChartAudit-项目演示视频-v3.mp4"

import sys  # noqa: E402

sys.path.insert(0, str(SKILL / "scripts"))
from jy_wrapper import JyProject  # noqa: E402

DRAFT_NAME = "ChartAudit_项目演示视频_v3"


def main() -> None:
    project = JyProject(DRAFT_NAME, overwrite=True, width=1600, height=900)
    seg = project.add_media_safe(str(VIDEO), start_time="0s", track_name="VideoTrack")
    print("[media]", bool(seg), flush=True)
    project.add_text_simple(
        "ChartAudit · 科研图表与源数据核验",
        start_time="0.5s", duration="4s",
        track_name="Title", font_size=12.0, color_rgb=(1, 1, 1),
        anim_in="复古打字机",
    )
    result = project.save()
    print("[draft]", json.dumps(result, ensure_ascii=False), flush=True)

    draft_dir = Path(result["draft_path"])
    for name in ("draft_info.json", "draft_content.json", "draft_meta_info.json"):
        p = draft_dir / name
        print(f"[check] {name}: {p.exists()} {p.stat().st_size if p.exists() else 0}", flush=True)


if __name__ == "__main__":
    main()
