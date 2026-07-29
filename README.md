# 🐥 当一个文科生决定转行

> 不用准备好了再出发 ✨

一个基于AI+爬虫的文科生转行规划工具。基于真实招聘数据，为文科背景的同学提供个性化的转行建议和落地规划。

![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.109+-green.svg)

## ✨ 项目特点

- **真实数据驱动**：爬取智联招聘、拉勾网等平台的实时岗位数据
- **AI生成规划**：基于Kimi API，结合用户画像和市场数据，生成个性化转行方案
- **双轨规划**：Plan A（稳健型）和 Plan B（成长型），满足不同风险偏好
- **温暖共情的语气**：不只是冷冰冰的数据，更像一位有经验的前辈在给你建议

## 🛠️ 技术栈

| 层级 | 技术 |
|------|------|
| 前端 | 原生 HTML/JS + 小鸡黄主题 💛 |
| 后端 | FastAPI + Python 3.10+ |
| 数据源 | boss-cli（逆向 BOSS 直聘 API）+ 失败回退 Mock |
| AI | Kimi API (OpenAI兼容) |

## 🚀 快速开始

### 1. 克隆项目

```bash
git clone https://github.com/yourusername/career-transition-agent.git
cd career-transition-agent
```

### 2. 配置后端

```bash
cd backend

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env，填入你的 Kimi API Key
```

### 3. 启动服务

**一键启动（推荐）：**

```bash
./start.sh          # 默认 8000 端口
./start.sh 8080     # 或指定端口
```

脚本会自动检查依赖、释放被占端口并启动服务，然后浏览器打开 `http://localhost:8000` 即可。

**手动启动：**

```bash
cd backend
uvicorn app.main:app --reload --port 8000
# 浏览器打开 http://localhost:8000
```

### 4. 使用

1. 浏览器打开 `frontend/index.html`
2. 填写表单（基本信息 → 技能与经历 → 转行意向）
3. 点击「生成我的转行规划」
4. 等待 30-60 秒，查看报告

## 🔌 可插拔数据源架构（核心设计）

业务层只调用 `datasource.fetch_jobs()`，完全不关心数据来源。底层数据源
按优先级自动降级，任何一级失败都不会中断服务：

| 级别 | 数据源 | 说明 | 默认 |
|------|--------|------|------|
| 0 | `opportunity_pack + public_web` | 剧场场务、音乐剧演员、短剧演员等小众方向机会库；由预置样本 + 公开网页采集结果 + 用户粘贴公告组成 | ✅ 命中小众方向时启用 |
| 1 | `boss` | boss-cli 真实抓取，需登录 | 关闭（`BOSS_ENABLED=true` 开启） |
| 2 | `dataset + public_ats` | 主流转行岗位库；由每日公开公司招聘页采集结果 + 内置 226+ 条样本组成 | ✅ 启用 |
| 3 | `mock` | 最小兜底演示数据，永不失败 | 兜底 |

响应带 `data_source` / `data_source_label` / `source_note` / `is_real_data` / `job_count`，前端据此展示数据来源徽章。
**换数据源只改 `datasource.py` 一个文件，业务代码零改动** —— 这是可插拔的价值。

### 主流转行岗位库每日更新

主流岗位不在用户提交表单时现爬，而是预先每天更新到
`backend/app/scraper/jobs_dataset_crawled.json`，报告生成时优先使用每日更新数据，
再回退到内置 `jobs_dataset.json`。

**当前默认启用源：**

- 腾讯招聘公开接口：已验证可访问，当前一次更新抓到 583 条原始岗位，并归类出 936 条方向样本

**已列入配置、待逐个验证后启用的公司：**

- 字节跳动、阿里巴巴、拼多多、美团、百度、京东、小米
- 宝洁中国、联合利华中国

配置文件：`backend/app/scraper/mainstream_sources.json`

**手动更新：**

```bash
./crawl_mainstream_jobs.sh        # 只更新主流转行岗位库
./daily_update_jobs.sh            # 同时更新主流岗位库 + 小众机会库
```

**每天定时更新示例（cron）：**

```bash
0 9 * * * cd /path/to/career-transition-agent && ./daily_update_jobs.sh >> logs/daily_update.log 2>&1
```

### 小众行业机会库

标准招聘网站不适合覆盖剧场场务、音乐剧演员、短剧演员这类方向，所以项目新增
`backend/app/scraper/industry_opportunities.json` 作为稳定的行业机会样本库，并支持从公开 URL
预采集真实网页结果到 `backend/app/scraper/industry_opportunities_crawled.json`。用户也可以在表单里
粘贴一条具体招募/JD，后端会把它整理成统一 job dict，和机会库一起送入报告生成器。

**抓取公开机会：**

```bash
./crawl_opportunities.sh                 # 抓默认公开源并写入爬取库
./crawl_opportunities.sh --dry-run       # 只预览，不写入
./crawl_opportunities.sh --category 音乐剧演员
```

默认公开源配置在 `backend/app/scraper/industry_sources.json`。当前已验证可抓
[Playbill Jobs](https://playbill.com/jobs) 的公开剧场/演员岗位；后续要扩中文源，只需往配置里加
公开页面 URL、方向、关键词和选择器。

这类报告会额外分析：

- 常见入口：剧场志愿者、场务助理、试镜、项目制拍摄、MCN/选角工作室等
- 准备材料：简历、照片、作品视频、声乐/台词/表演片段、现场履历
- 风险核验：培训费、模卡费、押金、独家约、肖像授权、结算周期、项目真实性

## 📊 真实抓取数据源（可选，进阶）

> 说明：智联/51job/拉勾等站点近年已升级为 JS 动态渲染 + 接口签名 + 严格反爬，
> 传统 `requests + BeautifulSoup` 裸抓已基本失效。本项目改用成熟的开源 CLI
> [`boss-cli`](https://github.com/jackwener/boss-cli)（逆向 BOSS 直聘官方 API）作为真实数据源，
> 它已内置扫码登录、Cookie 自动管理和反爬对抗，稳定性远高于自维护爬虫。

### 一、安装 boss-cli

```bash
pipx install kabi-boss-cli      # 推荐
# 或 pip install kabi-boss-cli
```

### 二、本地扫码登录（拿真实数据的前提）

```bash
boss login          # 用 BOSS 直聘 APP 扫码
boss status --json  # 确认 {"authenticated": true}
```

### 三、开启真实数据源

编辑 `.env`：

```bash
BOSS_ENABLED=true
BOSS_CLI_BIN=boss          # 若 boss 已在 PATH 中
```

启用后，`/api/generate-report` 会**优先**用真实数据；任何失败（未登录 / 超时 / 风控）
都会**自动回退到演示数据**，服务永不中断。返回体带 `data_source` 与 `is_real_data`
字段，前端可据此提示"真实数据 / 演示数据"。

### 四、服务器部署（无法扫码的场景）

云服务器上没有图形界面无法扫码，方案是：**本地登录 → 上传凭证**。

```bash
# 本地登录后，凭证位于 ~/.config/boss-cli/credential.json
scp ~/.config/boss-cli/credential.json  user@server:/opt/boss/credential.json
```

服务器 `.env` 指定路径即可：

```bash
BOSS_ENABLED=true
BOSS_CREDENTIAL=/opt/boss/credential.json
```

> 凭证约 7 天过期，需定期在本地重新登录并重传（可写成定时脚本）。

### 内置保护层（合规与稳定）

| 保护项 | 作用 |
|--------|------|
| 登录态健康检查 | 调用前先探测，未登录不做无谓请求 |
| 频率限制 | 进程内串行 + 最小请求间隔（默认 3s），降低风控概率 |
| 超时保护 | 子进程强制超时，杜绝挂死拖垮后端 |
| 失败回退 | 任何异常自动回退演示数据，服务永远可用 |
| 数据来源标注 | 每条数据带 `source`，报告可标注真实/演示 |

## 📝 报告结构

生成的报告包含以下章节：

1. **你的画像** - 一句话总结你的可迁移优势
2. **市场现状** - 基于真实数据的薪资、要求分析
3. **匹配度分析** - 你的技能 vs 岗位要求的对比
4. **Plan A 概述** - 稳健型路径
5. **Plan B 概述** - 成长型路径
6. **Plan A 详细方案** - 技能缺口 + 学习计划 + 本周行动 + 资源推荐
7. **Plan B 详细方案** - 同上
8. **最后想说** - 温暖有力的结尾

## 🗂️ 项目结构

```
career-transition-agent/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI 主入口
│   │   ├── scraper/
│   │   │   ├── datasource.py    # 可插拔数据源编排(三级降级)
│   │   │   ├── boss.py          # 级别1: BOSS直聘(boss-cli, 可选真实抓取)
│   │   │   ├── dataset.py       # 级别2: 内置真实数据集加载器
│   │   │   ├── jobs_dataset.json# 226+ 条真实感招聘数据集
│   │   │   ├── mock_data.py     # 级别3: 最小兜底演示数据
│   │   │   ├── zhaopin.py       # [已弃用] 智联爬虫
│   │   │   └── lagou.py         # [已弃用] 拉勾爬虫
│   │   └── agent/
│   │       └── report_generator.py  # 报告生成器
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   └── index.html               # 小鸡黄主题表单页面
├── FORM_SPEC.md                 # 表单设计规格
└── README.md
```

## ⚠️ 免责声明

1. 本项目仅供学习研究使用
2. 爬取数据时请遵守目标网站的 robots.txt 和相关法律法规
3. 生成的职业规划建议仅供参考，请结合实际情况判断

## 📄 License

MIT License

---

如果你也是文科生，正在考虑转行，希望这个小工具能给你一些方向和勇气 🐥
