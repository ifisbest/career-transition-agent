import asyncio
import aiohttp
import random
from typing import List, Dict
from bs4 import BeautifulSoup
import json


class ZhaopinScraper:
    """智联招聘爬虫"""

    def __init__(self):
        self.base_url = "https://sou.zhaopin.com"
        self.session = None
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
        }

    async def _init_session(self):
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(headers=self.headers)

    async def search(self, keyword: str, city: str, limit: int = 30) -> List[Dict]:
        """搜索岗位"""
        await self._init_session()

        # 城市映射（简化版）
        city_codes = {
            "北京": "530",
            "上海": "538",
            "广州": "763",
            "深圳": "765",
            "杭州": "653",
            "成都": "801",
        }
        city_code = city_codes.get(city, "530")

        jobs = []
        page = 1

        try:
            while len(jobs) < limit and page <= 3:
                # 使用API接口（需要逆向，这里简化处理）
                # MVP阶段使用HTML解析
                url = f"https://sou.zhaopin.com/?jl={city_code}&kw={keyword}&p={page}"

                async with self.session.get(url, timeout=10) as resp:
                    if resp.status != 200:
                        break

                    html = await resp.text()
                    page_jobs = self._parse_list(html)
                    jobs.extend(page_jobs)

                    if not page_jobs:
                        break

                page += 1
                await asyncio.sleep(random.uniform(0.5, 1.5))

        except Exception as e:
            print(f"智联爬取失败: {e}")

        return jobs[:limit]

    def _parse_list(self, html: str) -> List[Dict]:
        """解析职位列表"""
        soup = BeautifulSoup(html, 'html.parser')
        jobs = []

        # 智联职位卡片选择器
        cards = soup.find_all('div', class_='joblist-box__item') or soup.find_all('a', class_='contentpile__content__wrapper__item')

        for card in cards[:10]:
            try:
                job = self._extract_job(card)
                if job:
                    jobs.append(job)
            except Exception as e:
                continue

        return jobs

    def _extract_job(self, card) -> Dict:
        """提取单个职位信息"""
        # 尝试多种选择器
        title = self._get_text(card, ['joblist-box__item-title', 'contentpile__content__wrapper__item__info__box__jobname'])
        company = self._get_text(card, ['company-title', 'contentpile__content__wrapper__item__info__box__companyname'])
        salary = self._get_text(card, ['joblist-box__item-salary', 'contentpile__content__wrapper__item__info__box__salary'])

        # 经验/学历要求
        requirements = card.find_all('span', class_=lambda x: x and ('require' in x or 'tag' in x))
        req_list = [r.get_text(strip=True) for r in requirements[:3]]

        # 职位描述（从详情页获取，MVP简化）
        desc = card.find('div', class_='joblist-box__item-desc')
        description = desc.get_text(strip=True) if desc else ""

        if not title:
            return None

        return {
            "title": title,
            "company": company or "未知公司",
            "salary": salary or "面议",
            "experience": self._extract_exp(req_list),
            "education": self._extract_edu(req_list),
            "tags": req_list,
            "description": description[:300],
            "source": "zhaopin"
        }

    def _get_text(self, parent, classes: List[str]) -> str:
        """尝试多个class获取文本"""
        for cls in classes:
            elem = parent.find(class_=cls)
            if elem:
                return elem.get_text(strip=True)
        return ""

    def _extract_exp(self, req_list: List[str]) -> str:
        """提取经验要求"""
        for req in req_list:
            if any(x in req for x in ["经验", "年", "应届", "不限"]):
                return req
        return "经验不限"

    def _extract_edu(self, req_list: List[str]) -> str:
        """提取学历要求"""
        for req in req_list:
            if any(x in req for x in ["本科", "硕士", "大专", "学历"]):
                return req
        return "学历不限"

    async def close(self):
        if self.session and not self.session.closed:
            await self.session.close()
