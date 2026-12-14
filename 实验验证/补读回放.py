"""Replay only the missing-bar postprocessor, without sending source tables to it."""

import sys, json, csv, hashlib, time, statistics, html
from pathlib import Path
from datetime import datetime

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent))
from backend.bar_recovery import recover_missing


def read(p):
    return json.loads(p.read_text("utf8"))


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def put(p, obj):
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False), "utf8")


def rate(x):
    return "—" if x is None else f"{x:.2%}"


def fmt(v):
    return "—" if v is None else f"{v:.6g}"


def main(src):
    if read(src / "run.json")["stage"] != "pilot":
        raise ValueError("仅用于预实验")
    out = src / ("补读回放_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    out.mkdir()
    with (src / "盲选.csv").open(encoding="utf-8-sig") as f:
        choices = {row["tag"]: row["index"] for row in csv.DictReader(f)}
    before = [json.loads(l) for l in (src / "raw.jsonl").read_text("utf8").splitlines()]
    pairs = []
    unchanged = 0
    for r in sorted(before, key=lambda x: x["id"]):
        if r["method"] != "hybrid":
            continue
        key = r["id"]
        idx = choices[r["tag"]]
        if not key.startswith("P"):
            raise ValueError(key)
        rows = r["rows"]
        previous = [a["chart_value"] for a in rows]
        start = time.monotonic()
        recover_missing((src / (key + ".png")).read_bytes(), rows)
        elapsed = time.monotonic() - start
        for v, a in zip(previous, rows):
            if v is not None:
                assert a["chart_value"] == v
                unchanged += 1
        a = rows[int(idx)] if idx != "X" else {}
        pairs.append(
            (
                key,
                idx,
                previous[int(idx)] if idx != "X" else None,
                a,
                r["error"],
                elapsed,
            )
        )
    assert len(pairs) == 20
    put(out / "回放输出.json", before)
    # Score only after freezing numeric predictions.
    gold = read(D / "04_评分专用/真实答案.json")
    data = []
    for key, idx, old, a, error, elapsed in pairs:
        v = a.get("chart_value")
        g = float(gold[key]["gold_value"])
        relative = lambda x: abs(x - g) / abs(g) if x is not None else None
        data.append(
            dict(
                id=key,
                index=idx,
                before=old,
                after=v,
                gold=g,
                old_error=relative(old),
                new_error=relative(v),
                state="原有读数"
                if old is not None
                else "新增待复核"
                if v is not None
                else "未输出",
                reason=error or a.get("reason") or "无法唯一匹配目标",
                old_reason=a.get("recovery", {}).get("original_reason", ""),
                extra_seconds=round(elapsed, 4),
            )
        )
    with (out / "逐题对照.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=data[0])
        w.writeheader()
        w.writerows(data)

    def stats(col):
        es = [r[col] for r in data if r[col] is not None]
        return dict(
            n=len(es),
            acc2=sum(x <= 0.02 + 1e-12 for x in es) / 20,
            acc5=sum(x <= 0.05 + 1e-12 for x in es) / 20,
            mape=statistics.mean(es),
        )

    a, b = stats("old_error"), stats("new_error")
    print(a, b, "unchanged", unchanged)
    for r in data:
        if r["state"] != "原有读数":
            print(r["id"], r["after"], rate(r["new_error"]))
    print(out)
    put(
        out / "回放汇总.json",
        dict(
            original=a,
            with_review=b,
            unchanged_rows=unchanged,
            sha256={
                p.name: digest(p)
                for p in [
                    src / "raw.jsonl",
                    src / "盲选.csv",
                    D.parent / "backend/bar_recovery.py",
                    Path(__file__),
                ]
            },
        ),
    )
    cards = ""
    for r in sorted(
        data, key=lambda r: {"新增待复核": 0, "未输出": 1, "原有读数": 2}[r["state"]]
    ):
        i = r["id"]
        g = gold[i]
        tag = html.escape(r["state"])
        markers = ""
        explanation = ""
        if tag == "新增待复核":
            row = next(x for x in before if x["id"] == i and x["method"] == "hybrid")[
                "rows"
            ][int(r["index"])]
            for kind, point in (
                ("old", row["recovery"]["original_position"]),
                ("new", row["position"]),
            ):
                markers += f'<i class="{kind}" style="left:{point["x"]*100:.3f}%;top:{point["y"]*100:.3f}%"></i>'
            explanation = "橙圈为原定位，蓝点为重新测量的柱端。"
        if tag == "未输出":
            explanation = "未取得可唯一匹配的实心柱或可靠数值轴，保留原状态。"
        cards += f"""<article data-status="{tag}"><figure><a href="../{i}.png"><img src="../{i}.png" loading="lazy">{markers}</a><figcaption>{explanation}</figcaption></figure><section><h2>{i}　<small>{tag}</small></h2>
        <p>{html.escape(next(x['question'] for x in read(D/'01_真实读图/任务.json') if x['id']==i))}</p>
        <b>原读数 {fmt(r['before'])}　→　当前 {fmt(r['after'])}　｜　标准值 {fmt(r['gold'])}　｜　相对误差 {rate(r['new_error'])}</b>
        <p>{html.escape(r['old_reason'] or '')}　{html.escape(r['reason'])}</p>
        <a href="../../../01_真实读图/图片/{i}.png">论文原图</a>　<a href="../../../04_评分专用/真实源表/{g['local_source']}">原始数据</a></section></article>"""
    doc = f"""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ChartAudit · 预实验补读对照</title>
    <style>body{{margin:28px auto;max-width:1150px;padding:0 3%;background:#f1f5fa;font:16px/1.6 'Microsoft YaHei',sans-serif;color:#192f49}}header,article{{background:white;border-top:3px solid #3464ab;margin:16px 0;padding:20px}}article{{display:grid;grid-template-columns:30% 1fr;gap:20px}}figure{{margin:0;text-align:center;align-self:center}}figure a{{position:relative;display:inline-block;max-width:100%}}img{{display:block;max-width:100%;max-height:340px}}figcaption{{font-size:12px;color:#526981}}i{{position:absolute;transform:translate(-50%,-50%);border-radius:50%;box-shadow:0 0 0 1px white}}i.old{{width:14px;height:14px;border:2px solid #f17714}}i.new{{background:#0359dc;width:8px;height:8px;border:1px solid white}}a,small{{color:#17579d}}h2{{margin:0}}table{{border-collapse:collapse;width:100%}}td,th{{text-align:left;padding:9px;border-bottom:1px solid #dce6f5}}nav{{background:#f1f5fa;position:sticky;top:0;padding:10px 0}}button{{font:inherit;border:1px solid #a0b4ce;background:white;padding:6px 13px;cursor:pointer}}.active{{background:#22538e;color:white}}@media(max-width:800px){{article{{display:block}}header{{overflow:auto}}}}</style>
    <small>CHARTAUDIT　/　20 张预实验图　/　固定模型输出回放</small><h1>缺失读数能恢复多少？</h1>
    <header><table><tr><th>统计口径</th><th>有效目标</th><th>2% 以内</th><th>5% 以内</th><th>有效读数 MAPE</th></tr>
    <tr><th>原始运行</th><td>{a['n']} / 20</td><td>{rate(a['acc2'])}</td><td>{rate(a['acc5'])}</td><td>{rate(a['mape'])}</td></tr>
    <tr><th>含待复核估读</th><td>{b['n']} / 20</td><td>{rate(b['acc2'])}</td><td>{rate(b['acc5'])}</td><td>{rate(b['mape'])}</td></tr></table>
    <p>沿用首次运行的裁剪图、模型返回和盲选行号。先独立估读再取标准值评分。已输出的 {unchanged} 行数值均未更改。没有重新调用模型。分母含失败与未输出，MAPE 只统计有读数的目标。</p>
    <p>新增数字均为待复核候选。网页中的橙圈为原定位，蓝点为新柱端，点击查看原图。这里只衡量数值是否落入容差，不代表系统已自动确认。这 20 张图参与了调试，不能据此推断新样本准确率。</p>
    <a href="../预实验报告.html">首次运行报告</a>　<a href="逐题对照.csv">下载逐题对照</a>　<a href="回放汇总.json">汇总和文件指纹</a></header>
    <nav><button>全部</button><button>新增待复核</button><button>未输出</button><button>原有读数</button></nav>{cards}
    <script>const bs=document.querySelectorAll('button');bs.forEach(b=>b.onclick=()=>{{bs.forEach(x=>x.classList.toggle('active',x===b));document.querySelectorAll('article').forEach(a=>a.hidden=b.textContent!='全部'&&a.dataset.status!=b.textContent)}});bs[0].click()</script></html>"""
    (out / "改进对照.html").write_text(doc, "utf8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
