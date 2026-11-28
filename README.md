# 红果短剧监控平台

面向个人监控名单的短剧数据平台。目标规模：500+ 部；目标更新频率：每天一次；展示方式：公开网页 + Excel。

## 当前版本说明（重要）

本仓库先交付数据管理、趋势计算、网页看板和 Excel 导出骨架。红果数据源适配器尚未接通：目前没有经过验证、可稳定合法读取 500+ 部剧目动态指标的公开接口。因此，工作流现在只负责构建与发布，不会伪造指标。页面会明确显示“尚无采集数据”。

真实播放量只接受明确的独立播放次数字段；热度不能替代播放量。没有可靠来源时，play_count 留空。

## 文件说明

- data/watchlist.csv：监控名单，一行一部剧，使用红果剧目 ID。
- data/daily_metrics.csv：每日数据快照，数据源接通后由采集程序追加。
- scripts/build.py：校验数据、计算增量、生成网页 JSON 和 Excel。
- web/：静态网页。
- .github/workflows/pages.yml：每天北京时间 10:17 构建并发布，也支持手动运行。

## 监控名单格式

编辑 data/watchlist.csv，保留表头：

```csv
series_id,title,enabled,source_url
```

series_id 必须是稳定的红果剧目 ID；不要仅用剧名作为唯一标识。enabled 填 true 或 false。

## 每日数据格式

data/daily_metrics.csv 的列：

date,series_id,title,heat,favorites,likes,comments,play_count,rank,release_date,episodes,genres,source,source_url,fetched_at

未知数值留空。genres 多个题材用竖线分隔，例如 都市|甜宠。同一日期、同一 series_id 只能有一条记录。

## 本地构建

需要 Python 3.11+：

```bash
pip install -r requirements.txt
python scripts/build.py
```

输出 docs/data/dashboard.json 和 docs/exports/hongguo-monitor.xlsx。

## GitHub Pages 部署

1. 仓库 Settings → Pages。
2. Build and deployment → Source 选择 GitHub Actions。
3. Actions → Build and deploy dashboard → Run workflow 可手动发布。
4. 发布地址：https://wp995638a.github.io/hongguo-monitor/

定时任务为每天北京时间 10:17（GitHub Actions 可能延迟执行）。

## 下一阶段：红果数据源适配

接入前必须验证公开页面/接口返回字段、稳定性、访问规则及平台条款。采集器将遵守 robots.txt、平台规则和合理请求频率，不使用绕过登录、验证码、访问控制或反爬机制的方法。500+ 剧目先以 50 部试运行，再逐步扩容。

## 数据质量原则

- 不把热度解释成播放次数。
- 缺失值留空，不补造、不估算。
- 日增/7日/30日变化只在存在对应历史观测时计算。
- 每条数据保留来源与采集时间。
- 本仓库为公开仓库，提交的数据、剧目名单和导出的文件均可能被公众读取。