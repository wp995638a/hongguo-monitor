# 红果短剧监控平台

个人短剧数据监控项目，目标为 500+ 部自选剧目、每日更新、公开网页看板和 Excel 导出。

## 当前状态（请先阅读）

V1 已有：数据录入模板、数据校验与趋势计算脚本、Excel 生成、静态网页、GitHub Actions 定时构建工作流。

**第三方采集器已加入，但尚未启用：** `scripts/collect_apify.py` 使用 Apify 上的 SocialDataX Hongguo Actor 查询剧目详情。必须在 GitHub 仓库 Actions Secrets 中设置 `APIFY_API_TOKEN` 后，定时工作流才会执行真实采集；未设置时只构建网页，不会产生采集数据。第三方服务按成功结果计费，首次可使用其免费试用额度验证。

真实播放量只接受独立、可核验的公开播放次数。热度不是播放量。未获取的字段留空。

## 文件位置

- `config/watchlist.csv`：监控名单（剧目 ID、剧名、详情页链接、启用状态、备注）。
- `data/daily_metrics.csv`：每日指标输入文件。
- `data/snapshots/`：构建时按日期生成的历史 JSON 快照。
- `scripts/build.py`：数据校验、日/7日/30日增量、Excel 和网页生成。
- `docs/index.html`、`docs/data.json`：GitHub Pages 网页及数据。
- `docs/exports/hongguo_monitor.xlsx`：网页可下载的 Excel 文件。
- `.github/workflows/daily.yml`：每天北京时间 10:30 运行，也支持手动运行。

## 监控名单格式

编辑 `config/watchlist.csv`，表头如下：

```csv
series_id,title,detail_url,enabled,notes
```

建议使用稳定的红果剧目 ID。不要只用剧名作为唯一标识。enabled 填 TRUE 或 FALSE。

## 每日数据格式

`data/daily_metrics.csv` 每行是一部剧在某日的一条观测记录，字段：

`date,series_id,title,genre,release_date,episodes,heat,favorites,likes,comments,play_count,board,rank,source_url,collected_at`

- date：YYYY-MM-DD。
- series_id：稳定剧目 ID。
- genre：题材标签。
- release_date：上线日期。
- episodes：集数。
- heat/favorites/likes/comments：热度、收藏、点赞、评论。
- play_count：独立真实播放次数；无可靠公开来源时留空。
- board/rank：榜单名称和名次；不在榜时留空。
- source_url/collected_at：来源链接和采集时间。

未知值留空，不要填 0 或估算值。

## 部署

1. 在仓库 Settings → Pages。
2. Build and deployment → Source 选择 **GitHub Actions**。
3. Actions 页面运行 **Daily Hongguo Monitor**，或等待每天北京时间 10:30 的定时构建。
4. 发布网址：`https://wp995638a.github.io/hongguo-monitor/`。

GitHub Actions 定时运行可能延迟。首次发布前需要在 Settings → Pages 选择 GitHub Actions。

## 数据源接入原则

下一阶段先验证公开页面/接口返回字段、访问规则、robots.txt、稳定性及平台条款。只使用允许访问的公开数据，不绕过登录、验证码、访问控制或反爬机制。先用 50 部剧目小规模试运行，再逐步扩至 500+。

## 数据口径

- 热度与真实播放量是不同指标。
- 累计指标下降也如实记录。
- 日增按上一条有效观测计算；7日和30日增量只在有对应历史基准时计算。
- 本仓库为公开仓库，名单、数据、历史记录和 Excel 都可能被公众读取。