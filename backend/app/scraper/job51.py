import asyncio
import aiohttp
import json
import random
import re
from typing import List, Dict
from bs4 import BeautifulSoup


class Job51Scraper:
    """51job（前程无忧）爬虫"""

    def __init__(self):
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

        # 51job城市代码（简化版）
        city_codes = {
            "北京": "010000",
            "上海": "020000",
            "广州": "030200",
            "深圳": "040000",
            "杭州": "080200",
            "成都": "090200",
        }
        city_code = city_codes.get(city, "010000")

        jobs = []
        page = 1

        try:
            while len(jobs) < limit and page <= 3:
                # 51job搜索URL
                url = f"https://search.51job.com/list/{city_code},000000,0000,00,9,99,{keyword},2,{page}.html"

                async with self.session.get(url, timeout=15) as resp:
                    if resp.status != 200:
                        print(f"51job status: {resp.status}")
                        break

                    html = await resp.text()
                    page_jobs = self._parse_list(html)

                    if not page_jobs:
                        # 尝试备用解析方式
                        page_jobs = self._parse_list_backup(html)

                    jobs.extend(page_jobs)
                    print(f"51job page {page}: got {len(page_jobs)} jobs")

                    if len(page_jobs) < 5:
                        break

                page += 1
                await asyncio.sleep(random.uniform(1, 2))

        except Exception as e:
            print(f"51job爬取失败: {e}")

        return jobs[:limit]

    def _parse_list(self, html: str) -> List[Dict]:
        """解析职位列表 - 方式1"""
        soup = BeautifulSoup(html, 'html.parser')
        jobs = []

        # 51job职位列表选择器
        items = soup.find_all('div', class_='el') or soup.find_all('div', class_='job-item')

        for item in items[:15]:
            try:
                job = self._extract_job(item)
                if job and job.get('title'):
                    jobs.append(job)
            except Exception as e:
                continue

        return jobs

    def _parse_list_backup(self, html: str) -> List[Dict]:
        """备用解析方式"""
        jobs = []

        # 尝试从script标签中提取JSON数据
        soup = BeautifulSoup(html, 'html.parser')
        scripts = soup.find_all('script')

        for script in scripts:
            text = script.string or ""
            if 'job_name' in text or 'job_title' in text:
                # 尝试解析嵌入式数据
                try:
                    # 提取window.__SEARCH_RESULT__类似的数据
                    match = re.search(r'window\.__SEARCH_RESULT__\s*=\s*(\{.*?\});', text, re.DOTALL)
                    if match:
                        data = json.loads(match.group(1))
                        job_list = data.get('engine_search_result', [])
                        for item in job_list[:20]:
                            jobs.append({
                                "title": item.get('job_name', ''),
                                "company": item.get('company_name', ''),
                                "salary": item.get('providesalary_text', '面议'),
                                "experience": item.get('attribute_text', ['经验不限'])[2] if len(item.get('attribute_text', [])) > 2 else '经验不限',
                                "education": item.get('attribute_text', ['学历不限'])[-1] if item.get('attribute_text') else '学历不限',
                                "tags": [],
                                "description": item.get('job_desc', '')[:300],
                                "source": "51job"
                            })
                except:
                    pass

        return jobs

    def _extract_job(self, item) -> Dict:
        """提取单个职位信息"""
        # 职位名称
        title_elem = item.find('a') or item.find('span', class_='job-name')
        title = title_elem.get_text(strip=True) if title_elem else ""

        # 公司
        company_elem = item.find('a', class_=lambda x: x and 'company' in x) or item.find('span', class_='company-name')
        company = company_elem.get_text(strip=True) if company_elem else "未知公司"

        # 薪资
        salary_elem = item.find('span', class_=lambda x: x and 'salary' in x) or item.find('strong')
        salary = salary_elem.get_text(strip=True) if salary_elem else "面议"

        # 地点、经验、学历
        tags = item.find_all('span', class_=lambda x: x and ('tag' in x or 'require' in x))
        tag_texts = [t.get_text(strip=True) for t in tags]

        # 提取经验和学历
        experience = "经验不限"
        education = "学历不限"

        for tag in tag_texts:
            if any(x in tag for x in ["年", "经验", "应届"]):
                experience = tag
            elif any(x in tag for x in ["本科", "大专", "硕士", "学历"]):
                education = tag

        if not title:
            return None

        return {
            "title": title,
            "company": company,
            "salary": salary,
            "experience": experience,
            "education": education,
            "tags": tag_texts[:5],
            "description": "",
            "source": "51job"
        }

    async def close(self):
        if self.session and not self.session.closed:
            await self.session.close()
