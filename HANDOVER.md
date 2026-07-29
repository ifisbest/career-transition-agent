# 文科生转行 Agent —— 开发纪要与技术上下文

> 本文档用于向他人/其他 AI 快速交接项目全貌：做了什么、为什么这么做、踩过哪些坑、当前状态。
> 项目仓库：https://github.com/ifisbest/career-transition-agent
> 定位：求职**面试作品**（小型 MVP，本地为主，暂不强求云部署）

---

## 一、项目一句话简介

一个 AI 职业规划 Agent：文科生填写背景与转行意向 → 系统结合招聘数据 → 大模型生成个性化"双轨转行规划报告"（Plan A 稳健 / Plan B 成长）。

**技术栈**：FastAPI + 原生 HTML/JS（小鸡黄主题）+ DeepSeek 大模型 + 可插拔数据源。

---

## 二、核心架构：两层可插拔降级（本项目最大亮点）

业务层只调用统一入口，底层数据源/生成器可自由插拔、按优先级自动降级，任何一环失败都不会让服务中断。

### 第一层：数据源（`backend/app/scraper/datasource.py`）
优先级从高到低，失败自动降级：

0. **opportunity_pack + public_web**（`industry_opportunity.py` + `industry_opportunities.json` + `industry_opportunities_crawled.json`）— 剧场场务、音乐剧演员、短剧演员等小众方向机会库；支持预置样本、公开 URL 采集结果、用户粘贴公告三类输入
1. **boss**（`boss.py`）— 通过开源 CLI `kabi-boss-cli` 逆向抓取 BOSS 直聘真实数据，需登录，默认关闭（`BOSS_ENABLED`）
2. **dataset + public_ats**（`dataset.py` + `jobs_dataset.json` + `jobs_dataset_crawled.json`）— 主流转行岗位库；每日公开公司招聘页采集结果优先，内置 226 条样本兜底
3. **mock**（`mock_data.py`）— 最小兜底演示数据，永不失败

### 第二层：报告生成（`backend/app/agent/report_engine.py`）
1. **LLM**（`report_generator.py`）— 调 DeepSeek（OpenAI 兼容），个性化生成，需 `LLM_API_KEY`
2. **template**（`mock_report_generator.py`）— 无 key / 调用失败时回退的模板生成器

### 关键设计价值
- 换数据源 / 换模型只改一个编排文件，业务代码零改动
- 任何一层任何一环失败都自动降级，用户永远拿到 `200 OK` 的完整报告
- API 响应带 `data_source` / `is_real_data` / `ai_generated` / `ai_model`，前端据此显示徽章

---

## 三、当前运行状态（已验证）

| 能力 | 状态 | 说明 |
|------|------|------|
| 服务启动 | ✅ | `./start.sh` 一键启动，自动找 python/装依赖/清端口 |
| 数据源 | ✅ dataset+public_ats / opportunity_pack / public_web | 主流方向走每日更新岗位库；剧场/音乐剧/短剧等小众方向走行业机会库 |
| AI 报告 | ✅ DeepSeek | `LLM_API_KEY` 已配置，实测真实生成（非模板） |
| boss 实时抓取 | ⚠️ 可通但脆弱 | 见下方"踩坑记录"，默认不启用 |
| 降级容错 | ✅ | 实测 boss 失败 → 自动降级 dataset → DeepSeek 出报告 → 200 OK |
| 表单自由填写 | ✅ | 专业/技能/兴趣/学习投入均支持自定义输入 |
| 用户粘贴公告 | ✅ | 可粘贴招募/JD文本，用于小众机会匹配和风险核验 |
| 小众公开网页采集 | ✅ | `./crawl_opportunities.sh` 已可抓公开 URL，实测 Playbill Jobs 抓到 20 条并写入 `industry_opportunities_crawled.json` |
| 主流公开岗位采集 | ✅ | `./crawl_mainstream_jobs.sh` 已接入腾讯招聘公开接口；当前抓到 583 条原始岗位，归类为 936 条方向样本并写入 `jobs_dataset_crawled.json` |

---

## 四、关键技术决策与理由

### 决策 1：放弃自研爬虫，改用现成 CLI
- 原项目自带 zhaopin/lagou/job51 三个爬虫，**均已失效**（站点升级 JS 渲染+接口签名+反爬，裸抓拿不到数据，实际一直在跑 mock）。
- 结论：面试作品不该自研逆向爬虫（投入大、维护累、合规风险高、面试负分）。改用成熟开源 `boss-cli`，它已封装逆向 API + 扫码登录 + 反爬对抗。

### 决策 2：数据源默认用内置数据集，而非实时抓取
- boss 实时抓取"能通但极脆弱"（见踩坑记录）。
- 面试展示"实时爬招聘网站"是**合规雷区**，反而减分。
- 内置脱敏真实数据集 + 可插拔架构，既有真实感又零风险，是更聪明的工程权衡。

### 决策 3：报告生成用 DeepSeek
- 便宜、中文好、OpenAI 兼容，改动小。
- 做成"有 key 用真 AI，无 key 回退模板"的第二层降级。

---

## 五、踩坑记录（boss-cli 真实抓取全过程）

尝试接入 boss 实时抓取时，**逐一撞上逆向工具的所有脆弱点**，很有参考价值：

1. **扫码登录缺 token** — 手机扫码只完成 App 端认证，Web 抓数据需要 `__zp_stoken__`。
   → 解法：改用电脑 Chrome 打开 zhipin.com 登录，boss-cli 从浏览器读 Cookie。
2. **脚本误报未登录** — `start.sh` 原来判 `authenticated`（会飘 + Chrome 占用读 cookie 超时）。
   → 解法：改判 `credential_present`（稳定），能否抓由 export 验证、失败自动降级。
3. **端口占用** — 旧服务没杀干净，8000 被占。
   → 解法：清理进程 + 强化脚本端口清理（重试 + 自动切换端口）。
4. **Chrome 占用 Cookie** — boss 读 cookie 时 Chrome 独占文件锁导致超时。
   → 解法：`Cmd+Q` 完全退出 Chrome。
5. **`__zp_stoken__` 过期（死穴）** — 该反爬 token 有效期仅十几分钟~半小时，操作过程中就失效。
   → **无解**，逆向工具的结构性缺陷。

**最终结论**：boss 真实抓取"能通但极脆弱"，验证了"默认用数据集"这一决策的正确性。整个降级链路经受住了真实失败的考验（boss 失败 → 自动降级 dataset → DeepSeek 生成 → 200 OK，用户无感知）。

---

## 六、目录结构（关键文件）

```
career-transition-agent/
├── start.sh                          # 一键启动（支持 --real 开真实数据）
├── backend/
│   ├── .env                          # LLM_API_KEY 等配置（不入库）
│   ├── .env.example                  # 配置模板
│   └── app/
│       ├── main.py                   # FastAPI 入口，/api/generate-report
│       ├── scraper/
│       │   ├── datasource.py         # 数据源编排（三级降级）
│       │   ├── boss.py               # BOSS 适配器（boss-cli，含保护层）
│       │   ├── dataset.py            # 内置数据集加载器
│       │   ├── jobs_dataset.json     # 226 条真实感招聘数据
│       │   └── mock_data.py          # 兜底演示数据
│       └── agent/
│           ├── report_engine.py      # 报告生成编排（LLM→模板降级）
│           ├── report_generator.py   # DeepSeek 调用
│           └── mock_report_generator.py  # 模板生成器
└── frontend/index.html               # 前端（同步到 backend/app/static/）
```

---

## 七、如何运行

```bash
cd career-transition-agent
./start.sh            # 默认端口 8000，内置数据集 + DeepSeek
./start.sh --real     # 尝试 boss 实时抓取（需先 boss login + 退出 Chrome）
# 浏览器打开 http://localhost:8000
```

环境变量（`backend/.env`）：
```
LLM_API_KEY=sk-...            # DeepSeek key（有则用真 AI）
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_MODEL=deepseek-chat
BOSS_ENABLED=false            # 是否启用 boss 实时抓取
```

---

## 八、面试可用的技术故事

> "我做了一个 AI 职业规划 Agent，技术上设计了**两层可插拔降级架构**：数据层（实时抓取→内置数据集→兜底）和生成层（大模型→模板）。我接入过 BOSS 直聘实时抓取，但实测发现它依赖 `__zp_stoken__` 反爬 token，有效期仅十几分钟、极不稳定且有合规风险，所以默认改用脱敏数据集，实时抓取作为可选源。任何一环失败都会自动降级，保证用户永远拿到完整报告（200 OK），无感知。这是**可用性、稳定性、合规性的综合权衡**。"

---

## 九、后续可选（未做）

- 市场数据可视化卡片（薪资分布、技能热度图）
- 云部署（Railway/Render/云服务器）
- 数据源/AI 健康检查脚本
