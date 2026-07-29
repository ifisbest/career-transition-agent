import json
import os
from typing import List, Dict
import aiohttp

from .resource_search import search_learning_resources


class ReportGenerator:
    """
    报告生成器 - 调用大模型 API（默认 DeepSeek，OpenAI 兼容）。

    通过环境变量灵活配置，切换模型无需改代码：
      LLM_API_KEY   大模型 API Key（必填才会启用真实生成）
      LLM_BASE_URL  接口地址，默认 DeepSeek: https://api.deepseek.com/v1
      LLM_MODEL     模型名，默认 deepseek-chat
    """

    def __init__(self, api_key: str = None):
        # 优先 LLM_API_KEY；兼容旧的 KIMI_API_KEY / DEEPSEEK_API_KEY
        self.api_key = (api_key or os.getenv("LLM_API_KEY")
                        or os.getenv("DEEPSEEK_API_KEY") or os.getenv("KIMI_API_KEY"))
        self.base_url = os.getenv("LLM_BASE_URL", "https://api.deepseek.com/v1")
        self.model = os.getenv("LLM_MODEL", "deepseek-chat")

    def is_available(self) -> bool:
        """是否配置了可用的 API Key"""
        return bool(self.api_key)

    async def generate(self, profile, jobs: List[Dict]) -> str:
        """生成转行规划报告（调用大模型）"""
        if not self.api_key:
            raise RuntimeError("未配置 LLM_API_KEY，无法调用大模型")

        # 分析招聘数据
        market_analysis = self._analyze_jobs(jobs)
        # 搜索可核验的学习资源候选，再交给 DeepSeek 引用
        learning_resources = await search_learning_resources(profile, market_analysis, jobs)
        # 构建 prompt
        prompt = self._build_prompt(profile, market_analysis, jobs, learning_resources)

        async with aiohttp.ClientSession() as session:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": self._system_prompt()},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.7,
                "max_tokens": 4000
            }

            timeout = aiohttp.ClientTimeout(total=90)
            async with session.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload,
                timeout=timeout,
            ) as resp:
                if resp.status != 200:
                    text = await resp.text()
                    raise Exception(f"LLM API error: {resp.status} - {text[:300]}")

                result = await resp.json()
                return result["choices"][0]["message"]["content"]

    def _analyze_jobs(self, jobs: List[Dict]) -> Dict:
        """分析招聘数据"""
        if not jobs:
            return {}

        # 薪资分析
        salaries = []
        for job in jobs:
            salary = job.get("salary", "")
            # 简单解析薪资范围
            if "K" in salary or "k" in salary:
                salaries.append(salary)

        # 经验要求统计
        exp_levels = {}
        edu_levels = {}
        opportunity_types = {}
        risk_levels = {}
        source_types = {}
        all_tags = []

        for job in jobs:
            exp = job.get("experience", "经验不限")
            exp_levels[exp] = exp_levels.get(exp, 0) + 1

            edu = job.get("education", "学历不限")
            edu_levels[edu] = edu_levels.get(edu, 0) + 1

            opportunity_type = job.get("opportunity_type")
            if opportunity_type:
                opportunity_types[opportunity_type] = opportunity_types.get(opportunity_type, 0) + 1

            risk_level = job.get("risk_level")
            if risk_level:
                risk_levels[risk_level] = risk_levels.get(risk_level, 0) + 1

            source_type = job.get("source_type") or job.get("source")
            if source_type:
                source_types[source_type] = source_types.get(source_type, 0) + 1

            tags = job.get("tags", [])
            all_tags.extend(tags)

        # 高频技能标签
        tag_count = {}
        for tag in all_tags:
            tag_count[tag] = tag_count.get(tag, 0) + 1
        top_tags = sorted(tag_count.items(), key=lambda x: x[1], reverse=True)[:10]

        return {
            "total_jobs": len(jobs),
            "salary_range": self._extract_salary_range(salaries),
            "experience_distribution": exp_levels,
            "education_distribution": edu_levels,
            "top_skills": top_tags,
            "opportunity_types": opportunity_types,
            "risk_distribution": risk_levels,
            "source_types": source_types,
            "user_pasted_count": source_types.get("user_pasted_listing", 0),
        }

    def _extract_salary_range(self, salaries: List[str]) -> str:
        """提取薪资范围"""
        if not salaries:
            return "面议"

        # 简化的薪资解析
        all_values = []
        for s in salaries[:20]:
            # 匹配数字
            import re
            nums = re.findall(r'\d+', s)
            if nums:
                all_values.extend([int(n) for n in nums])

        if all_values:
            return f"{min(all_values)}K-{max(all_values)}K"
        return "面议"

    def _system_prompt(self) -> str:
        """系统提示词"""
        return """你是一位温暖、专业的职业规划师，专门帮助文科生转行。你的语气要：

1. 温暖共情：先肯定用户已有的优势，让他们感到被理解
2. 简洁有力：不说废话，每句话都要有信息量
3. 具体可行：给出能立刻执行的建议，而不是空洞的鼓励

重要原则：
- 不要用"只要努力就能成功"这类鸡汤
- 不要用"你很有潜力"这类模糊的赞美
- 要具体到用户的专业、技能和目标岗位
- 相信用户的能力，但也要诚实地说出差距

报告结构：
1. 用户画像（一句话总结优势）
2. 市场现状（基于为用户匹配到的岗位/机会）
3. 匹配度分析
4. 近岸路径（先写概述，再写详细方案：技能缺口、学习计划、实习/过渡岗位策略、本周行动、推荐资源）
5. 远航路径（先写概述，再写详细方案：技能缺口、学习计划、实习/过渡岗位策略、本周行动、推荐资源）
6. 结尾（温暖有力的收尾）

路径定义：
- 近岸路径不是"短期路径"，而是基于用户已有能力、经历和当前招聘市场入口，选择一个更容易开始、更容易验证、更容易形成第一份转行证据的方向。
- 远航路径不是"长期路径"，而是基于用户的兴趣、目标上限和职业想象，选择一个更有挑战、更需要补足能力证明，但也更可能接近理想状态的方向。
- 用户填写的学习投入时间，只用于安排两条路径内部的学习节奏、行动密度和阶段目标，不用于区分哪条是近岸、哪条是远航。

判断近岸路径时，优先考虑：
- 已有能力迁移度高
- 岗位入口更清晰
- 作品/经历可以较快补齐
- 市场上存在更多初级或过渡岗位
- 试错成本相对低

判断远航路径时，优先考虑：
- 更接近用户真正想去的方向
- 职业上限或成长空间更大
- 对作品集、项目经验、数据能力、行业理解等要求更高
- 需要更强的能力证明
- 短期直接求职风险更高，但值得设计台阶进入

格式要求：
- 用 Markdown 输出
- 每个一级章节之间必须用一行 --- 分隔
- 不要把所有内容挤成一整段
- 少用 Markdown 表格；只有在"匹配度分析"这种横向比较确实更清楚时才使用表格
- 不要使用"Plan A/Plan B"作为标题，统一使用"近岸路径/远航路径"
- 不要把近岸路径和远航路径写成"3个月 vs 1年"的时间差异。两条路径都要根据用户填写的学习投入时间生成对应节奏。
- 推荐书籍必须用 Markdown 链接指向豆瓣；推荐课程必须用 Markdown 链接指向 B 站或公开课程平台

如果目标方向是剧场场务、音乐剧演员、短剧演员等小众行业：
- 不要硬套互联网岗位逻辑，要分析"行业机会"而不是只分析招聘岗位
- 必须说明常见入口、作品/试镜/履历材料、收入形态、城市集中度和项目制风险
- 如果用户粘贴了招募公告，要单独做真假/风险核验，尤其提醒培训费、模卡费、押金、独家约、肖像授权、结算周期
- 不要鼓励用户为不透明机会付费，不要给出保证录用式判断"""

    def _build_prompt(self, profile, market: Dict, jobs: List[Dict], resources: Dict = None) -> str:
        """构建用户提示词"""

        # 用户画像
        user_info = f"""
【用户画像】
- 专业：{profile.major}
- 学历：{profile.degree}
- 状态：{profile.status}
- 目标城市：{', '.join(profile.cities)}
- 核心技能：{', '.join(profile.skills)}
- 掌握工具：{', '.join(profile.tools) if profile.tools else '无'}
- 经历/成果：{profile.experience or '无'} / {profile.portfolio or '无'}
- 兴趣方向：{', '.join(profile.interests)}
- 目标岗位：{profile.target_job or profile.interests[0]}
- 粘贴公告：{'有，需单独分析' if getattr(profile, 'opportunity_text', '') else '无'}
- 可投入时间：{profile.study_months}
"""

        # 市场数据
        market_info = f"""
【为用户匹配到的岗位/机会】（共{market.get('total_jobs', 0)}条，不是用户提供的数据）
- 薪资区间：{market.get('salary_range', '面议')}
- 经验要求分布：{json.dumps(market.get('experience_distribution', {}), ensure_ascii=False)}
- 学历要求分布：{json.dumps(market.get('education_distribution', {}), ensure_ascii=False)}
- 高频技能要求：{', '.join([t[0] for t in market.get('top_skills', [])[:5]])}
- 机会类型分布：{json.dumps(market.get('opportunity_types', {}), ensure_ascii=False)}
- 风险等级分布：{json.dumps(market.get('risk_distribution', {}), ensure_ascii=False)}
"""

        # 示例岗位
        sample_jobs = "\n".join([
            (
                f"- {j.get('title', '未知机会')} | {j.get('company', '未知来源')} | "
                f"{j.get('city', '城市未标注')} | {j.get('salary', '薪资未标注')} | "
                f"{j.get('experience', '经验不限')} | 要求：{', '.join(j.get('tags', [])[:4])} | "
                f"风险：{j.get('risk_level', '未标注')}"
            )
            for j in jobs[:5]
        ])

        pasted_opportunity = ""
        if getattr(profile, "opportunity_text", ""):
            pasted_opportunity = f"""
【用户粘贴的公告/JD】
{profile.opportunity_text[:1200]}
"""
        resource_info = self._format_resources(resources or {})

        return f"""{user_info}

{market_info}

【示例岗位】
{sample_jobs}

{resource_info}

{pasted_opportunity}

请基于以上为用户匹配到的岗位/机会，生成一份转行规划报告。要求：
1. 语言温暖但有力量，像一位有经验的前辈在真诚建议
2. 承认转行的难度，但更强调用户已有的优势
3. 不要写"你提供的30条招聘数据"、"你给我的招聘数据"、"系统自动岗位库"；要写"为你匹配到的岗位/机会"
4. 近岸路径和远航路径分别各占一个一级章节；每个章节内部先写"概述"，再写"详细方案"
5. 两条路径都要有具体的技能缺口清单、学习计划、实习/过渡岗位策略、本周可执行的行动、推荐资源
6. 推荐资源只能从【已搜索到的学习资源候选】中选择；书籍必须给豆瓣链接，课程必须给 B 站或公开课程平台链接
7. 学习计划里不要只写"学习商业数据分析课程/学习内容运营课程"这种泛泛表述；必须直接写具体课程 Markdown 链接，例如：[课程名](https://...)
8. 近岸路径和远航路径各至少引用 2 个具体课程链接；如果书籍候选合适，也引用 1 本豆瓣书籍链接
9. 两条路径都必须包含"实习/过渡岗位策略"，写清楚应投哪些实习、兼职、项目制、校招/社招初级岗位，关键词怎么搜，简历该突出什么
10. 不要只让用户自己做项目；项目/作品集只能作为投递实习和初级岗位的证据，不是唯一行动
11. 如果用户是"在校生"或"应届生"，必须优先规划实习、日常实习、暑期实习、校招提前批/秋招；如果用户已工作，改成兼职项目、短期项目、初级岗位和内部转岗
12. 如果候选资源与方向不匹配，就不要硬推荐链接，改写为"可搜索关键词：..."
13. 不要声称自己实时搜索或核验过；可以写"可直接打开的课程是..."
14. 如果有用户粘贴公告，必须增加"这条机会是否值得投"和"投递前核验清单"
15. 对项目制、试镜、签约、演出/拍摄类机会，要明确收入波动、权益条款和安全边界
16. 每个一级章节之间用一行 --- 分隔，方便前端分区展示
17. 结尾要有情感共鸣，呼应"不用准备好了再出发"的主题
"""

    def _format_resources(self, resources: Dict) -> str:
        """格式化搜索到的学习资源候选，供 DeepSeek 选择引用。"""
        books = resources.get("books", [])
        courses = resources.get("courses", [])

        def fmt(items):
            if not items:
                return "- 未搜索到足够可靠的候选"
            return "\n".join(
                f"- {item.get('title', '未命名资源')} | {item.get('url', '')}"
                for item in items
                if item.get("url")
            ) or "- 未搜索到足够可靠的候选"

        return f"""
【已搜索到的学习资源候选】
书籍候选（优先豆瓣链接）：
{fmt(books)}

课程候选（优先 B 站/公开课程平台链接）：
{fmt(courses)}
"""

    def _extract_job_requirements(self, jobs: List[Dict]) -> List[str]:
        """提取岗位要求关键词"""
        all_reqs = []
        for job in jobs:
            desc = job.get("description", "")
            tags = job.get("tags", [])
            all_reqs.extend(tags)
        return list(set(all_reqs))
