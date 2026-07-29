"""
公开行业机会采集器
==================

用途：预先抓取公开网页中的剧场/演员/短剧机会，写入
industry_opportunities_crawled.json，再由 industry_opportunity.py 自动合并。

设计边界：
- 只抓公开 URL，不登录，不绕反爬，不高频请求；
- 适合手动或定时运行，不放在用户提交表单的同步链路里；
- 解析失败只影响本次更新，不影响内置机会包。
"""

import argparse
import asyncio
import hashlib
import json
import logging
import os
import re
from datetime import datetime, timezone
from typing import Dict, Iterable, List, Optional
from urllib.parse import urljoin

import aiohttp
from bs4 import BeautifulSoup

from .industry_opportunity import RISK_TERMS, SKILL_TERMS, reload_cache

logger = logging.getLogger("industry_crawler")

BASE_DIR = os.path.dirname(__file__)
DEFAULT_SOURCES_PATH = os.path.join(BASE_DIR, "industry_sources.json")
DEFAULT_OUTPUT_PATH = os.path.join(BASE_DIR, "industry_opportunities_crawled.json")

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "career-transition-agent/1.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

CITY_TERMS = [
    "北京",
    "上海",
    "广州",
    "深圳",
    "杭州",
    "成都",
    "武汉",
    "南京",
    "西安",
    "重庆",
    "天津",
    "New York",
    "Brooklyn",
    "Chicago",
    "Los Angeles",
    "Boston",
    "Austin",
    "Washington",
    "Philadelphia",
    "Remote",
]


def load_sources(path: str = DEFAULT_SOURCES_PATH) -> List[Dict]:
    with open(path, "r", encoding="utf-8") as f:
        sources = json.load(f)
    if not isinstance(sources, list):
        raise ValueError("industry_sources.json 必须是数组")
    return [source for source in sources if source.get("enabled", True)]


async def crawl_sources(
    sources: List[Dict],
    timeout: int = 20,
    per_source_limit: Optional[int] = None,
) -> Dict[str, List[Dict]]:
    timeout_cfg = aiohttp.ClientTimeout(total=timeout)
    connector = aiohttp.TCPConnector(limit_per_host=2)

    async with aiohttp.ClientSession(
        headers=DEFAULT_HEADERS,
        timeout=timeout_cfg,
        connector=connector,
    ) as session:
        crawled: Dict[str, List[Dict]] = {}
        for source in sources:
            try:
                jobs = await crawl_source(session, source, per_source_limit)
            except Exception as e:
                logger.warning("采集失败: %s (%s)", source.get("name", source.get("url")), e)
                jobs = []

            if not jobs:
                continue

            category = source["category"]
            crawled.setdefault(category, []).extend(jobs)
            await asyncio.sleep(float(source.get("delay_seconds", 1.0)))

    return dedupe_dataset(crawled)


async def crawl_source(
    session: aiohttp.ClientSession,
    source: Dict,
    per_source_limit: Optional[int] = None,
) -> List[Dict]:
    url = source["url"]
    async with session.get(url) as resp:
        if resp.status >= 400:
            raise RuntimeError(f"HTTP {resp.status}")
        html = await resp.text(errors="ignore")

    candidates = extract_candidate_blocks(html, source)
    limit = per_source_limit or int(source.get("max_items", 20))
    jobs = []
    for text, href in candidates:
        job = build_web_opportunity(text, href, source)
        if job:
            jobs.append(job)
        if len(jobs) >= limit:
            break

    logger.info("采集完成: %s -> %s 条", source.get("name", url), len(jobs))
    return jobs


def extract_candidate_blocks(html: str, source: Dict) -> List[tuple[str, str]]:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "form", "nav", "footer"]):
        tag.decompose()

    selectors = source.get("selectors") or ["article", "li", "a", "section", "div"]
    min_len = int(source.get("min_text_length", 16))
    max_len = int(source.get("max_text_length", 280))
    keywords = [str(k).lower() for k in source.get("keywords", [])]

    found: List[tuple[str, str]] = []
    seen = set()
    for selector in selectors:
        for node in soup.select(selector):
            text = normalize_text(node.get_text(" ", strip=True))
            if not is_candidate(text, keywords, min_len, max_len):
                continue

            href = ""
            if node.name == "a":
                href = node.get("href", "")
            else:
                link = node.find("a", href=True)
                if link:
                    href = link.get("href", "")

            absolute_href = urljoin(source["url"], href) if href else source["url"]
            if not is_allowed_href(absolute_href, source):
                continue
            key = (text, absolute_href)
            if key in seen:
                continue
            seen.add(key)
            found.append((text, absolute_href))

    if found:
        return found

    page_text = soup.get_text("\n", strip=True)
    for line in split_text_lines(page_text):
        text = normalize_text(line)
        if not is_candidate(text, keywords, min_len, max_len):
            continue
        if not is_allowed_href(source["url"], source):
            continue
        if text in seen:
            continue
        seen.add(text)
        found.append((text, source["url"]))
    return found


def is_allowed_href(href: str, source: Dict) -> bool:
    include = source.get("href_must_contain") or []
    exclude = source.get("href_must_not_contain") or []
    if include and not any(pattern in href for pattern in include):
        return False
    if exclude and any(pattern in href for pattern in exclude):
        return False
    return True


def is_candidate(text: str, keywords: Iterable[str], min_len: int, max_len: int) -> bool:
    if len(text) < min_len or len(text) > max_len:
        return False
    lowered = text.lower()
    if any(bad in lowered for bad in ["privacy policy", "cookie", "newsletter", "sign up"]):
        return False
    return any(keyword and keyword in lowered for keyword in keywords)


def build_web_opportunity(text: str, href: str, source: Dict) -> Optional[Dict]:
    category = source["category"]
    keywords = source.get("keywords", [])
    matched_keywords = [
        keyword for keyword in keywords
        if str(keyword).lower() in text.lower()
    ]
    if not matched_keywords:
        return None

    risk_flags = [term for term in RISK_TERMS if term in text]
    tags = list(dict.fromkeys(matched_keywords + [term for term in SKILL_TERMS if term in text]))[:8]
    now = datetime.now(timezone.utc).isoformat()
    content_hash = hashlib.sha1(f"{href}|{text}".encode("utf-8")).hexdigest()[:12]

    return {
        "category": category,
        "title": source.get("title_prefix", "") + compact_title(text),
        "company": source.get("name", "公开网页"),
        "city": extract_city(text) or source.get("default_city", "以来源页面为准"),
        "salary": extract_salary(text) or "以来源页面为准",
        "experience": "以来源页面为准",
        "education": "以来源页面为准",
        "tags": tags or ["公开网页", "待核验"],
        "description": text[:1000],
        "requirements": [text[:180]],
        "source": "public_web",
        "source_type": "public_web_crawl",
        "opportunity_type": detect_opportunity_type(text, category),
        "work_period": extract_work_period(text) or "以来源页面为准",
        "risk_level": "high" if risk_flags else "medium",
        "risk_flags": risk_flags,
        "source_url": href,
        "crawled_at": now,
        "content_hash": content_hash,
        "data_note": "公开网页自动采集结果，使用前建议核验原始页面",
    }


def compact_title(text: str) -> str:
    title = text.strip()
    title = re.sub(r"\s+", " ", title)
    if len(title) <= 80:
        return title
    separators = [" - ", " | ", "：", ":", "，", ","]
    for sep in separators:
        if sep in title:
            head = title.split(sep)[0].strip()
            if 8 <= len(head) <= 80:
                return head
    return f"{title[:77]}..."


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def split_text_lines(text: str) -> List[str]:
    return [
        line.strip()
        for line in re.split(r"[\n\r。；;]+", text)
        if line and line.strip()
    ]


def extract_city(text: str) -> str:
    lowered = text.lower()
    for city in CITY_TERMS:
        if city.lower() in lowered:
            return city
    return ""


def extract_salary(text: str) -> str:
    patterns = [
        r"\d+\s*[-~到]\s*\d+\s*[kK]",
        r"\d+\s*[kK]\s*[-~到]\s*\d+\s*[kK]",
        r"\d+\s*[-~到]\s*\d+\s*元\s*/?\s*(天|日|场|月)?",
        r"\d+\s*元\s*/?\s*(天|日|场|月)",
        r"\$\d+(?:,\d{3})?(?:\s*[-~]\s*\$?\d+(?:,\d{3})?)?",
        r"(Paid|Unpaid|Stipend|Salary)",
        r"薪资[:：]?\s*[^，。；\n]{2,24}",
        r"报酬[:：]?\s*[^，。；\n]{2,24}",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return match.group(0).strip()
    return ""


def extract_work_period(text: str) -> str:
    patterns = [
        r"\d{1,2}/\d{1,2}\s*[-~]\s*\d{1,2}/\d{1,2}",
        r"\d{4}[-/]\d{1,2}[-/]\d{1,2}",
        r"\d+\s*(天|日|周|个月|月)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(0).strip()
    return ""


def detect_opportunity_type(text: str, category: str) -> str:
    lowered = text.lower()
    if any(term in text for term in ["试镜", "招募", "演员"]) or "audition" in lowered or "performer" in lowered:
        return "试镜/招募"
    if "intern" in lowered or "实习" in text:
        return "实习"
    if "stage manager" in lowered or "technical" in lowered or "场务" in text or "舞台" in text:
        return "剧场技术/执行"
    if "paid" in lowered or "全职" in text:
        return "工作机会"
    return category


def dedupe_dataset(data: Dict[str, List[Dict]]) -> Dict[str, List[Dict]]:
    deduped: Dict[str, List[Dict]] = {}
    for category, jobs in data.items():
        seen = set()
        bucket = deduped.setdefault(category, [])
        for job in jobs:
            key = (
                job.get("content_hash"),
                job.get("source_url"),
                job.get("title"),
            )
            if key in seen:
                continue
            seen.add(key)
            bucket.append(job)
    return deduped


def write_output(data: Dict[str, List[Dict]], output_path: str = DEFAULT_OUTPUT_PATH) -> None:
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    reload_cache()


def summarize(data: Dict[str, List[Dict]]) -> str:
    total = sum(len(jobs) for jobs in data.values())
    parts = [f"{category}: {len(jobs)}" for category, jobs in data.items()]
    return f"共 {total} 条（{'; '.join(parts)}）"


async def async_main(args: argparse.Namespace) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    sources = load_sources(args.sources)
    if args.category:
        sources = [source for source in sources if source.get("category") == args.category]
    if not sources:
        print("没有可用采集源")
        return 1

    data = await crawl_sources(
        sources=sources,
        timeout=args.timeout,
        per_source_limit=args.limit,
    )
    print(summarize(data))

    if args.dry_run:
        print(json.dumps(data, ensure_ascii=False, indent=2)[:4000])
        return 0 if data else 2

    if not data:
        print("没有采集到可写入的数据，已保留原文件")
        return 2

    write_output(data, args.output)
    print(f"已写入: {args.output}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="采集公开行业机会页面并更新本地机会库")
    parser.add_argument("--sources", default=DEFAULT_SOURCES_PATH, help="采集源配置 JSON")
    parser.add_argument("--output", default=DEFAULT_OUTPUT_PATH, help="输出 JSON")
    parser.add_argument("--category", default="", help="只采集某个方向，如 音乐剧演员")
    parser.add_argument("--limit", type=int, default=None, help="每个来源最多保留多少条")
    parser.add_argument("--timeout", type=int, default=20, help="单页请求超时秒数")
    parser.add_argument("--dry-run", action="store_true", help="只预览，不写入文件")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return asyncio.run(async_main(args))


if __name__ == "__main__":
    raise SystemExit(main())
