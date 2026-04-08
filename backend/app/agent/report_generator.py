import json
import os
from typing import List, Dict
import aiohttp


class ReportGenerator:
    """报告生成器 - 使用Kimi API"""

    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.getenv("KIMI_API_KEY")
        self.base_url = "https://api.moonshot.cn/v1"
        self.model = "kimi-latest"

    async def generate(self, profile, jobs: List[Dict]) -> str:
        """生成转行规划报告"""

        # 分析招聘数据
        market_analysis = self._analyze_jobs(jobs)

        # 构建prompt
        prompt = self._build_prompt(profile, market_analysis, jobs)

        # 调试：打印API Key前10位
        print(f"Using API Key: {self.api_key[:15]}...")

        # 调用Kimi API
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

            async with session.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload
            ) as resp:
                if resp.status != 200:
                    text = await resp.text()
                    raise Exception(f"Kimi API error: {resp.status} - {text}")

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
        all_tags = []

        for job in jobs:
            exp = job.get("experience", "经验不限")
            exp_levels[exp] = exp_levels.get(exp, 0) + 1

            edu = job.get("education", "学历不限")
            edu_levels[edu] = edu_levels.get(edu, 0) + 1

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
            "top_skills": top_tags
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
2. 市场现状（基于真实数据）
3. 匹配度分析
4. Plan A概述（稳健型）
5. Plan B概述（成长型）
6. Plan A详细方案（缺口+计划+本周行动+资源）
7. Plan B详细方案（缺口+计划+本周行动+资源）
8. 结尾（温暖有力的收尾）"""

    def _build_prompt(self, profile, market: Dict, jobs: List[Dict]) -> str:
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
- 可投入时间：{profile.study_months}
"""

        # 市场数据
        market_info = f"""
【市场数据】（基于{market.get('total_jobs', 0)}条招聘数据）
- 薪资区间：{market.get('salary_range', '面议')}
- 经验要求分布：{json.dumps(market.get('experience_distribution', {}), ensure_ascii=False)}
- 学历要求分布：{json.dumps(market.get('education_distribution', {}), ensure_ascii=False)}
- 高频技能要求：{', '.join([t[0] for t in market.get('top_skills', [])[:5]])}
"""

        # 示例岗位
        sample_jobs = "\n".join([
            f"- {j['title']} | {j['salary']} | {j['experience']} | 要求：{', '.join(j['tags'][:3])}"
            for j in jobs[:5]
        ])

        return f"""{user_info}

{market_info}

【示例岗位】
{sample_jobs}

请基于以上真实数据，生成一份转行规划报告。要求：
1. 语言温暖但有力量，像一位有经验的前辈在真诚建议
2. 承认转行的难度，但更强调用户已有的优势
3. Plan A和Plan B都要有具体的技能缺口清单、学习计划、本周可执行的行动、推荐的书籍和网课
4. 推荐资源要真实存在，不要编造
5. 结尾要有情感共鸣，呼应"不用准备好了再出发"的主题
"""

    def _extract_job_requirements(self, jobs: List[Dict]) -> List[str]:
        """提取岗位要求关键词"""
        all_reqs = []
        for job in jobs:
            desc = job.get("description", "")
            tags = job.get("tags", [])
            all_reqs.extend(tags)
        return list(set(all_reqs))
