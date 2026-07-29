"""
学习资源搜索层
==============

在调用 DeepSeek 生成报告前，先从公开搜索结果中收集可引用的书籍/课程候选：
  - 书籍：优先豆瓣 subject 页面
  - 课程：优先 B 站视频，也允许常见公开课程平台

DeepSeek 不直接联网搜索。报告生成时只能引用这里搜索到的候选链接，避免模型编造资源。
"""

import asyncio
import logging
import os
import re
from typing import Dict, List
from urllib.parse import parse_qs, unquote, urlparse

import aiohttp
from bs4 import BeautifulSoup

logger = logging.getLogger("resource_search")

BOOK_DOMAINS = ("douban.com",)
COURSE_DOMAINS = (
    "bilibili.com",
    "coursera.org",
    "edx.org",
    "classcentral.com",
    "icourse163.org",
    "imooc.com",
    "xuetangx.com",
)


async def search_learning_resources(profile, market: Dict, jobs: List[Dict]) -> Dict[str, List[Dict]]:
    """搜索与用户目标岗位相关的书籍和课程候选。"""
    if os.getenv("RESOURCE_SEARCH_ENABLED", "true").lower() in {"0", "false", "no"}:
        return {"books": [], "courses": []}

    topic = _primary_topic(profile)
    skill_terms = _skill_terms(profile, market, jobs)
    queries = _build_queries(topic, skill_terms)

    timeout_seconds = float(os.getenv("RESOURCE_SEARCH_TIMEOUT", "8"))
    timeout = aiohttp.ClientTimeout(total=timeout_seconds)
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
        )
    }

    try:
        async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
            book_tasks = [
                _search_duckduckgo(session, query, BOOK_DOMAINS, limit=2)
                for query in queries["books"]
            ]
            course_tasks = [
                _search_duckduckgo(session, query, COURSE_DOMAINS, limit=2)
                for query in queries["courses"]
            ]
            book_results, course_results = await asyncio.gather(
                _collect(book_tasks),
                _collect(course_tasks),
            )
    except Exception as e:
        logger.warning(f"[资源搜索] 搜索失败，跳过资源链接: {e}")
        book_results, course_results = [], []

    curated = _curated_resources(topic, skill_terms)

    return {
        "books": _dedupe(book_results + curated["books"])[:5],
        "courses": _dedupe(course_results + curated["courses"])[:8],
    }


async def _collect(tasks) -> List[Dict]:
    results = await asyncio.gather(*tasks, return_exceptions=True)
    items: List[Dict] = []
    for result in results:
        if isinstance(result, Exception):
            logger.debug(f"[资源搜索] 单个查询失败: {result}")
            continue
        items.extend(result)
    return items


def _primary_topic(profile) -> str:
    target = getattr(profile, "target_job", "") or ""
    interests = getattr(profile, "interests", []) or []
    if target.strip():
        return target.strip()
    for item in interests:
        if item and item != "其他":
            return item.strip()
    return "文科生 转行"


def _skill_terms(profile, market: Dict, jobs: List[Dict]) -> List[str]:
    terms = []
    terms.extend(getattr(profile, "skills", []) or [])
    terms.extend([name for name, _ in market.get("top_skills", [])[:5]])
    for job in jobs[:5]:
        terms.extend(job.get("tags", [])[:3])
    cleaned = []
    for term in terms:
        value = str(term).strip()
        if value and value not in cleaned and value != "其他":
            cleaned.append(value)
    return cleaned[:5]


def _build_queries(topic: str, skills: List[str]) -> Dict[str, List[str]]:
    main_skill = skills[0] if skills else topic
    second_skill = skills[1] if len(skills) > 1 else main_skill
    return {
        "books": [
            f"site:douban.com/subject {topic} 入门 书",
            f"site:douban.com/subject {main_skill} 书",
            f"site:douban.com/subject {topic} 职业发展",
        ],
        "courses": [
            f"site:bilibili.com/video {topic} 入门 课程",
            f"site:bilibili.com/video {main_skill} 教程",
            f"site:icourse163.org/course OR site:coursera.org/learn {second_skill} 课程",
        ],
    }


async def _search_duckduckgo(
    session: aiohttp.ClientSession,
    query: str,
    allowed_domains,
    limit: int = 3,
) -> List[Dict]:
    serpapi_key = os.getenv("SERPAPI_API_KEY", "").strip()
    if serpapi_key:
        return await _search_serpapi(session, query, allowed_domains, serpapi_key, limit)

    url = "https://duckduckgo.com/html/"
    async with session.get(url, params={"q": query}) as resp:
        if resp.status not in {200, 202}:
            raise RuntimeError(f"search status={resp.status}")
        html = await resp.text()

    soup = BeautifulSoup(html, "lxml")
    results = []
    for link in soup.select("a.result__a"):
        title = _clean_title(" ".join(link.get_text(" ", strip=True).split()))
        href = _normalize_url(link.get("href", ""))
        if not title or _too_generic(title) or not href or not _allowed(href, allowed_domains):
            continue
        results.append({"title": title, "url": href})
        if len(results) >= limit:
            break
    return results


async def _search_serpapi(
    session: aiohttp.ClientSession,
    query: str,
    allowed_domains,
    api_key: str,
    limit: int = 3,
) -> List[Dict]:
    async with session.get(
        "https://serpapi.com/search.json",
        params={
            "engine": "google",
            "q": query,
            "api_key": api_key,
            "num": max(limit * 2, 5),
            "hl": "zh-cn",
        },
    ) as resp:
        if resp.status != 200:
            text = await resp.text()
            raise RuntimeError(f"serpapi status={resp.status}: {text[:160]}")
        data = await resp.json()

    results = []
    for item in data.get("organic_results", []):
        title = _clean_title(item.get("title", ""))
        href = item.get("link", "")
        if not title or _too_generic(title) or not href or not _allowed(href, allowed_domains):
            continue
        results.append({"title": title, "url": href})
        if len(results) >= limit:
            break
    return results


def _normalize_url(href: str) -> str:
    if not href:
        return ""
    if href.startswith("//"):
        href = "https:" + href
    parsed = urlparse(href)
    if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
        qs = parse_qs(parsed.query)
        if qs.get("uddg"):
            return unquote(qs["uddg"][0])
    return href


def _allowed(url: str, allowed_domains) -> bool:
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    path = parsed.path.lower()
    if not any(domain in host for domain in allowed_domains):
        return False
    if "douban.com" in host:
        return "/subject/" in path
    if "bilibili.com" in host:
        return "/video/" in path
    if "icourse163.org" in host:
        return "/course/" in path and "index" not in path
    return True


def _clean_title(title: str) -> str:
    title = re.sub(r"\s*[-_|]\s*豆瓣.*$", "", title)
    title = re.sub(r"\s*[-_|]\s*bilibili.*$", "", title, flags=re.I)
    return title.strip()


def _too_generic(title: str) -> bool:
    generic_words = ("全部课程", "课程列表", "搜索结果", "排行榜", "首页")
    return any(word in title for word in generic_words)


def _dedupe(items: List[Dict]) -> List[Dict]:
    seen = set()
    unique = []
    for item in items:
        url = item.get("url", "")
        if not url or url in seen:
            continue
        seen.add(url)
        unique.append(item)
    return unique


def _curated_resources(topic: str, skills: List[str]) -> Dict[str, List[Dict]]:
    """稳定兜底资源：确保常见方向能给到具体课程链接。"""
    text = " ".join([topic, *skills]).lower()
    books: List[Dict] = []
    courses: List[Dict] = []

    def has(*words: str) -> bool:
        return any(word.lower() in text for word in words)

    if has("用户运营", "内容运营", "新媒体", "社群", "社区", "小红书", "内容创作", "文案", "增长"):
        books.extend([
            {"title": "用户运营方法论", "url": "https://book.douban.com/subject/35909030/"},
            {"title": "从0开始做运营 入门篇", "url": "https://book.douban.com/subject/26649866/"},
        ])
        courses.extend([
            {"title": "The Strategy of Content Marketing", "url": "https://www.coursera.org/learn/content-marketing"},
            {"title": "Meta Social Media Marketing Professional Certificate", "url": "https://www.coursera.org/professional-certificates/facebook-social-media-marketing"},
            {"title": "商业数据分析", "url": "https://www.icourse163.org/course/SEU-1465425167"},
        ])

    if has("数据", "sql", "python", "商业分析", "bi", "增长"):
        courses.extend([
            {"title": "Google Data Analytics Professional Certificate", "url": "https://www.coursera.org/professional-certificates/google-data-analytics"},
            {"title": "SQL for Data Science", "url": "https://www.coursera.org/learn/sql-for-data-science"},
            {"title": "Python for Everybody", "url": "https://www.coursera.org/specializations/python"},
            {"title": "商业数据分析", "url": "https://www.icourse163.org/course/SEU-1465425167"},
        ])

    if has("产品", "用户研究", "项目管理"):
        courses.extend([
            {"title": "Digital Product Management", "url": "https://www.coursera.org/learn/uva-darden-digital-product-management"},
            {"title": "Google Project Management Professional Certificate", "url": "https://www.coursera.org/professional-certificates/google-project-management"},
            {"title": "Google UX Design Professional Certificate", "url": "https://www.coursera.org/professional-certificates/google-ux-design"},
        ])

    if has("市场", "品牌", "公关", "营销"):
        courses.extend([
            {"title": "Marketing Analytics", "url": "https://www.coursera.org/learn/wharton-marketing-analytics"},
            {"title": "Meta Social Media Marketing Professional Certificate", "url": "https://www.coursera.org/professional-certificates/facebook-social-media-marketing"},
            {"title": "The Strategy of Content Marketing", "url": "https://www.coursera.org/learn/content-marketing"},
        ])

    if not courses:
        courses.extend([
            {"title": "Google Data Analytics Professional Certificate", "url": "https://www.coursera.org/professional-certificates/google-data-analytics"},
            {"title": "The Strategy of Content Marketing", "url": "https://www.coursera.org/learn/content-marketing"},
        ])

    return {"books": books, "courses": courses}
