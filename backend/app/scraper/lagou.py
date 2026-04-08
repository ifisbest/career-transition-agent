import asyncio
import aiohttp
import random
from typing import List, Dict
import json


class LagouScraper:
    """拉勾网爬虫（备用）"""

    def __init__(self):
        self.session = None
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Referer": "https://www.lagou.com/",
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "X-Requested-With": "XMLHttpRequest",
        }

    async def _init_session(self):
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(headers=self.headers)

    async def search(self, keyword: str, city: str, limit: int = 20) -> List[Dict]:
        """搜索岗位"""
        await self._init_session()

        # 先访问首页获取cookie
        try:
            await self.session.get("https://www.lagou.com", timeout=5)
        except:
            pass

        # 城市编码
        city_codes = {
            "北京": "2",
            "上海": "3",
            "广州": "213",
            "深圳": "215",
            "杭州": "6",
            "成都": "25",
        }
        city_code = city_codes.get(city, "2")

        jobs = []

        try:
            url = "https://www.lagou.com/jobs/positionAjax.json"
            data = {
                "first": "true",
                "pn": "1",
                "kd": keyword,
                "city": city,
            }

            async with self.session.post(url, data=data, timeout=10) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    jobs = self._parse_jobs(result, city)

            await asyncio.sleep(random.uniform(0.5, 1))

        except Exception as e:
            print(f"拉勾爬取失败: {e}")

        return jobs[:limit]

    def _parse_jobs(self, data: Dict, city: str) -> List[Dict]:
        """解析职位数据"""
        jobs = []

        try:
            content = data.get("content", {})
            results = content.get("positionResult", {}).get("result", [])

            for item in results:
                job = {
                    "title": item.get("positionName", ""),
                    "company": item.get("companyFullName", ""),
                    "salary": item.get("salary", "面议"),
                    "experience": item.get("workYear", "经验不限"),
                    "education": item.get("education", "学历不限"),
                    "tags": item.get("skillLables", []),
                    "description": item.get("positionDetail", "")[:300],
                    "source": "lagou"
                }
                jobs.append(job)

        except Exception as e:
            print(f"解析拉勾数据失败: {e}")

        return jobs

    async def close(self):
        if self.session and not self.session.closed:
            await self.session.close()
