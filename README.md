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
| 爬虫 | aiohttp + BeautifulSoup |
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

```bash
# 启动后端
cd backend
uvicorn app.main:app --reload --port 8000

# 前端直接用浏览器打开
open frontend/index.html
```

### 4. 使用

1. 浏览器打开 `frontend/index.html`
2. 填写表单（基本信息 → 技能与经历 → 转行意向）
3. 点击「生成我的转行规划」
4. 等待 30-60 秒，查看报告

## 📊 数据采集说明

本项目爬取以下招聘网站的数据（仅用于学习研究）：
- 智联招聘（主要数据源）
- 拉勾网（备用数据源）

爬取策略：
- 每城市最多采集30条数据
- 单用户请求最多查2个城市
- 添加随机延迟，避免对目标网站造成压力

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
│   │   │   ├── zhaopin.py       # 智联招聘爬虫
│   │   │   └── lagou.py         # 拉勾网爬虫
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
