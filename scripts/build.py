from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "data" / "daily_metrics.csv"
WATCHLIST = ROOT / "config" / "watchlist.csv"
SNAPSHOTS = ROOT / "data" / "snapshots"
DOCS = ROOT / "docs"
EXPORTS = DOCS / "exports"
FIELDS = ["date","series_id","title","genre","release_date","episodes","heat",
          "favorites","likes","comments","play_count","board","rank","source_url","collected_at"]
NUMERIC = {"episodes","heat","favorites","likes","comments","play_count","rank"}
METRICS = ["heat","favorites","likes","comments","play_count"]

def number(value):
    if value is None or str(value).strip() == "":
        return None
    try:
        return float(value) if "." in str(value) else int(value)
    except (TypeError, ValueError):
        return None

def read_rows():
    if not INPUT.exists():
        return []
    with INPUT.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    clean = []
    for row in rows:
        if not row.get("date") or not row.get("series_id"):
            continue
        item = {k: (row.get(k) or "").strip() for k in FIELDS}
        for key in NUMERIC:
            item[key] = number(item[key])
        clean.append(item)
    return clean

def growth(rows):
    by_id = defaultdict(list)
    for r in rows:
        by_id[r["series_id"]].append(r)
    for sid, history in by_id.items():
        history.sort(key=lambda x: (x["date"], x.get("collected_at","")))
        for r in history:
            current_day = date.fromisoformat(r["date"])
            same_id = [x for x in history if x["date"] < r["date"]]
            previous = same_id[-1] if same_id else None
            for metric in METRICS:
                value = r.get(metric)
                r[metric + "_daily_delta"] = (value - previous[metric]) if previous and value is not None and previous.get(metric) is not None else None
                for days in (7,30):
                    target = (current_day - timedelta(days=days)).isoformat()
                    base = next((x for x in reversed(history) if x["date"] == target), None)
                    r[f"{metric}_{days}d_delta"] = (value - base[metric]) if base and value is not None and base.get(metric) is not None else None
    return rows

def write_snapshot(rows):
    SNAPSHOTS.mkdir(parents=True, exist_ok=True)
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["date"]].append(row)
    for day, values in grouped.items():
        path = SNAPSHOTS / f"{day}.json"
        path.write_text(json.dumps({"date":day,"source":"manual_or_verified_import","items":values}, ensure_ascii=False, indent=2), encoding="utf-8")

def write_excel(rows, watch):
    EXPORTS.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "每日数据与增量"
    headers = FIELDS + [m+"_daily_delta" for m in METRICS] + [f"{m}_{d}d_delta" for m in METRICS for d in (7,30)]
    ws.append(headers)
    for row in rows:
        ws.append([row.get(h) for h in headers])
    wl = wb.create_sheet("监控名单")
    wl.append(["series_id","title","detail_url","enabled","notes","video_id","video_item_id","content_type","total_episodes"])
    for r in watch:
        wl.append([r.get(k,"") for k in ["series_id","title","detail_url","enabled","notes","video_id","video_item_id","content_type","total_episodes"]])
    log = wb.create_sheet("数据说明")
    for line in [
        ["说明","数值按输入文件原样记录；空值表示未获取，不代表为零。"],
        ["热度","平台热度值不等于真实播放次数。"],
        ["播放量","仅在有独立可靠公开字段时填写 play_count。"],
        ["7日/30日","仅与恰好 7/30 天前的数据比较，缺少基准时留空。"],
        ["来源","请在 source_url 中填写可核验的公开来源。"],
    ]:
        log.append(line)
    for sheet in wb.worksheets:
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="243B53")
        for col in sheet.columns:
            letter = get_column_letter(col[0].column)
            width = min(max(max(len(str(c.value or "")) for c in col)+2, 12), 34)
            sheet.column_dimensions[letter].width = width
    wb.save(EXPORTS / "hongguo_monitor.xlsx")

def write_site(rows, watch):
    DOCS.mkdir(parents=True, exist_ok=True)
    payload = {"generated_at":datetime.now(timezone.utc).isoformat(),"watchlist_count":len(watch),
               "row_count":len(rows),"items":rows,"watchlist":watch}
    (DOCS / "data.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    html = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>红果短剧监控台</title><style>
body{font-family:system-ui,-apple-system,"Microsoft YaHei",sans-serif;margin:0;background:#f4f6fa;color:#182230}header{background:#172b4d;color:white;padding:28px max(20px,calc((100% - 1180px)/2))}main{max-width:1180px;margin:24px auto;padding:0 18px}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}.card,section{background:white;border:1px solid #e2e8f0;border-radius:12px;padding:16px}.muted{color:#64748b;font-size:13px}.num{font-size:26px;font-weight:700;margin-top:6px}input{padding:10px;border:1px solid #cbd5e1;border-radius:8px;width:min(360px,90%);margin:16px 0}table{width:100%;border-collapse:collapse;background:white;font-size:13px}th,td{padding:10px;border-bottom:1px solid #e2e8f0;text-align:left;white-space:nowrap}th{background:#f8fafc}section{overflow:auto;margin-top:16px}.pill{background:#fff7ed;color:#9a3412;padding:4px 8px;border-radius:99px}a{color:#2563eb}</style></head><body><header><h1>红果短剧数据监控台</h1><div>自定义剧目 · 每日历史快照 · 趋势与 Excel</div></header><main><div class="cards"><div class="card"><div class="muted">监控名单数量</div><div class="num" id="watch">—</div></div><div class="card"><div class="muted">已录入数据行</div><div class="num" id="rows">—</div></div><div class="card"><div class="muted">数据生成时间</div><div id="time" style="margin-top:10px">—</div></div></div><p class="pill">当前版本尚未启用自动抓取；无数据时不会显示虚构数值。</p><p class="muted">热度不等于播放量。播放量没有独立可靠来源时显示为空。数据来源和录入口径请见 README。</p><input id="q" placeholder="搜索剧名或剧目 ID"><section><table><thead><tr><th>日期</th><th>剧名</th><th>题材</th><th>集数</th><th>热度</th><th>收藏</th><th>点赞</th><th>评论</th><th>播放量</th><th>榜单</th><th>排名</th><th>热度日增</th></tr></thead><tbody id="body"></tbody></table></section><p><a href="exports/hongguo_monitor.xlsx">下载 Excel 数据表</a> · <a href="data.json">查看 JSON 数据</a></p></main><script>
fetch('data.json').then(r=>r.json()).then(d=>{document.getElementById('watch').textContent=d.watchlist_count;document.getElementById('rows').textContent=d.row_count;document.getElementById('time').textContent=new Date(d.generated_at).toLocaleString();const body=document.getElementById('body');const latest=new Map();(d.items||[]).forEach(x=>latest.set(x.series_id,x));function render(){const q=document.getElementById('q').value.toLowerCase();body.innerHTML='';const shown=(d.watchlist||[]).filter(x=>(x.enabled||'').toLowerCase()==='true'&&(x.title+' '+x.series_id).toLowerCase().includes(q)).map(x=>Object.assign({date:'—',title:x.title,series_id:x.series_id,genre:'—',episodes:x.total_episodes||null,heat:null,favorites:null,likes:null,comments:null,play_count:null,board:'—',rank:null,heat_daily_delta:null},latest.get(x.series_id)||{}));shown.forEach(x=>{const tr=document.createElement('tr');[x.date,x.title,x.genre,x.episodes,x.heat,x.favorites,x.likes,x.comments,x.play_count,x.board,x.rank,x.heat_daily_delta].forEach(v=>{const td=document.createElement('td');td.textContent=v??'—';tr.appendChild(td)});body.appendChild(tr)})}document.getElementById('q').addEventListener('input',render);render()}).catch(()=>{document.getElementById('body').textContent='数据文件尚未生成，请检查 GitHub Actions。'});
</script></body></html>"""
    (DOCS / "index.html").write_text(html, encoding="utf-8")

def main():
    rows = growth(read_rows())
    watch = []
    if WATCHLIST.exists():
        with WATCHLIST.open(encoding="utf-8-sig", newline="") as f:
            watch = list(csv.DictReader(f))
    write_snapshot(rows)
    write_excel(rows, watch)
    write_site(rows, watch)
    print(f"构建完成：{len(watch)} 部监控名单，{len(rows)} 条数据记录。")

if __name__ == "__main__":
    main()
