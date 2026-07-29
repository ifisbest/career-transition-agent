"""
主流转行岗位公开源采集器
========================

用途：每天预采集公司官网/公开招聘接口岗位，写入 jobs_dataset_crawled.json，
再由 dataset.py 和内置 jobs_dataset.json 自动合并。

边界：
- 只访问公开招聘源（腾讯招聘 API / Greenhouse / Lever 等），不登录，不绕反爬；
- 适合定时任务，不放在用户提交表单的同步链路里；
- 采集失败保留原有内置数据集，不影响报告生成。
"""

import argparse
import asyncio
import hashlib
import html
import json
import logging
import os
import re
from datetime import datetime, timezone
from typing import Dict, Iterable, List, Optional
from urllib.parse import urlencode

import aiohttp
from bs4 import BeautifulSoup

logger = logging.getLogger("mainstream_crawler")

BASE_DIR = os.path.dirname(__file__)
DEFAULT_SOURCES_PATH = os.path.join(BASE_DIR, "mainstream_sources.json")
DEFAULT_OUTPUT_PATH = os.path.join(BASE_DIR, "jobs_dataset_crawled.json")

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "career-transition-agent/1.0 Safari/537.36"
    ),
    "Accept": "application/json,text/html;q=0.8,*/*;q=0.7",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

CATEGORY_RULES: Dict[str, List[str]] = {
    "内容运营": [
        "content operations",
        "content ops",
        "content strategist",
        "content strategy",
        "editorial",
        "editor",
        "copywriter",
        "seo",
        "localization",
        "community content",
        "内容",
        "内容运营",
        "内容策划",
        "新媒体",
        "编辑",
    ],
    "用户运营": [
        "community",
        "customer success",
        "customer experience",
        "support operations",
        "user operations",
        "trust and safety",
        "lifecycle",
        "operations associate",
        "merchant operations",
        "用户",
        "运营",
        "用户运营",
        "社区运营",
        "商家运营",
        "客户成功",
        "增长运营",
    ],
    "产品经理": [
        "product manager",
        "product management",
        "product operations",
        "product specialist",
        "product owner",
        "growth product",
        "产品",
        "产品经理",
        "产品运营",
    ],
    "市场策划": [
        "marketing",
        "growth marketing",
        "campaign",
        "demand generation",
        "field marketing",
        "event marketing",
        "lifecycle marketing",
        "go-to-market",
        "市场",
        "增长",
        "营销",
        "商业化",
        "商务拓展",
        "活动策划",
    ],
    "数据分析": [
        "data analyst",
        "business analyst",
        "analytics",
        "business intelligence",
        "data science",
        "insights",
        "research analyst",
        "数据",
        "分析",
        "商业分析",
        "经营分析",
        "数据运营",
        "策略分析",
    ],
    "HR": [
        "recruiter",
        "talent acquisition",
        "people operations",
        "people partner",
        "human resources",
        "hr",
        "recruiting",
        "人才",
        "招聘",
        "人力资源",
        "hrbp",
        "组织发展",
        "员工关系",
    ],
    "内容创作": [
        "creator",
        "producer",
        "social media",
        "video",
        "writer",
        "copywriter",
        "creative",
        "brand content",
        "内容创作",
        "短视频",
        "视频",
        "编导",
        "创作者",
    ],
    "品牌公关": [
        "brand",
        "communications",
        "public relations",
        "pr ",
        "corporate communications",
        "media relations",
        "comms",
        "品牌",
        "公关",
        "传播",
        "媒体关系",
        "品牌营销",
    ],
}

TAG_RULES: Dict[str, List[str]] = {
    "SQL": ["sql"],
    "数据分析": ["analytics", "data", "insights", "bi", "business intelligence", "数据", "分析"],
    "用户研究": ["research", "user insights", "ux", "用户研究", "用户洞察"],
    "项目管理": ["project management", "program management", "cross-functional", "项目管理", "项目推进"],
    "内容策划": ["content", "editorial", "copywriter", "seo", "内容", "策划", "编辑"],
    "活动策划": ["campaign", "event", "field marketing", "活动", "营销"],
    "用户增长": ["growth", "lifecycle", "acquisition", "增长", "用户"],
    "沟通表达": ["communications", "stakeholder", "partner", "沟通", "协作"],
    "招聘": ["recruiting", "recruiter", "talent", "招聘", "人才"],
    "产品设计": ["product", "roadmap", "requirements", "产品", "需求"],
}


def load_sources(path: str = DEFAULT_SOURCES_PATH) -> List[Dict]:
    with open(path, "r", encoding="utf-8") as f:
        sources = json.load(f)
    if not isinstance(sources, list):
        raise ValueError("mainstream_sources.json 必须是数组")
    return [source for source in sources if source.get("enabled", True)]


async def crawl_sources(
    sources: List[Dict],
    timeout: int = 30,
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
                logger.warning("采集失败: %s (%s)", source.get("name"), e)
                jobs = []

            for job in jobs:
                categories = classify_job(job)
                for category in categories:
                    crawled.setdefault(category, []).append(to_dataset_job(job, category))
            await asyncio.sleep(float(source.get("delay_seconds", 0.8)))

    return dedupe_dataset(crawled)


async def crawl_source(
    session: aiohttp.ClientSession,
    source: Dict,
    per_source_limit: Optional[int] = None,
) -> List[Dict]:
    provider = source.get("provider")
    if provider == "tencent":
        jobs = await crawl_tencent(session, source)
    elif provider == "greenhouse":
        jobs = await crawl_greenhouse(session, source)
    elif provider == "lever":
        jobs = await crawl_lever(session, source)
    else:
        raise ValueError(f"暂不支持的 provider: {provider}")

    limit = per_source_limit or int(source.get("max_items", 300))
    jobs = jobs[:limit]
    logger.info("采集完成: %s -> %s 条原始岗位", source.get("name"), len(jobs))
    return jobs


async def crawl_tencent(session: aiohttp.ClientSession, source: Dict) -> List[Dict]:
    page_size = int(source.get("page_size", 50))
    max_pages = int(source.get("max_pages", 2))
    keywords = source.get("query_keywords") or [""]

    jobs = []
    seen = set()
    for keyword in keywords:
        for page_index in range(1, max_pages + 1):
            params = {
                "timestamp": int(datetime.now(timezone.utc).timestamp() * 1000),
                "countryId": "",
                "cityId": "",
                "bgIds": "",
                "productId": "",
                "categoryId": "",
                "parentCategoryId": "",
                "attrId": "",
                "keyword": keyword,
                "pageIndex": page_index,
                "pageSize": page_size,
                "language": "zh-cn",
                "area": "cn",
            }
            url = source.get("url") or "https://careers.tencent.com/tencentcareer/api/post/Query"
            async with session.get(f"{url}?{urlencode(params)}") as resp:
                if resp.status >= 400:
                    raise RuntimeError(f"HTTP {resp.status}")
                payload = await resp.json(content_type=None)

            posts = (payload.get("Data") or {}).get("Posts") or []
            if not posts:
                break

            for item in posts:
                post_id = str(item.get("PostId") or item.get("RecruitPostId") or "")
                if post_id in seen:
                    continue
                seen.add(post_id)
                responsibility = item.get("Responsibility", "")
                requirement = item.get("Requirement", "")
                jobs.append({
                    "title": item.get("RecruitPostName", ""),
                    "company": source.get("name", "腾讯"),
                    "city": item.get("LocationName") or source.get("default_city", "中国大陆"),
                    "description": clean_html(f"{responsibility}\n{requirement}"),
                    "source_url": f"https://careers.tencent.com/jobdesc.html?postId={post_id}" if post_id else "https://careers.tencent.com/",
                    "department": " / ".join(filter(None, [
                        item.get("BGName", ""),
                        item.get("ProductName", ""),
                        item.get("CategoryName", ""),
                    ])),
                    "source_name": source.get("name", "腾讯"),
                    "source_type": "tencent",
                    "industry": source.get("industry", ""),
                    "raw_id": post_id,
                })
    return jobs


async def crawl_greenhouse(session: aiohttp.ClientSession, source: Dict) -> List[Dict]:
    board = source["board"]
    url = source.get("url") or f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true"
    async with session.get(url) as resp:
        if resp.status >= 400:
            raise RuntimeError(f"HTTP {resp.status}")
        payload = await resp.json(content_type=None)

    jobs = []
    for item in payload.get("jobs", []):
        location = item.get("location") or {}
        offices = item.get("offices") or []
        departments = item.get("departments") or []
        jobs.append({
            "title": item.get("title", ""),
            "company": source.get("name", board),
            "city": location.get("name") or join_names(offices) or source.get("default_city", "Global"),
            "description": clean_html(item.get("content", "")),
            "source_url": item.get("absolute_url", ""),
            "department": join_names(departments),
            "source_name": source.get("name", board),
            "source_type": "greenhouse",
            "industry": source.get("industry", ""),
            "raw_id": str(item.get("id", "")),
        })
    return jobs


async def crawl_lever(session: aiohttp.ClientSession, source: Dict) -> List[Dict]:
    company = source["company"]
    url = source.get("url") or f"https://api.lever.co/v0/postings/{company}?mode=json"
    async with session.get(url) as resp:
        if resp.status >= 400:
            raise RuntimeError(f"HTTP {resp.status}")
        payload = await resp.json(content_type=None)

    jobs = []
    for item in payload:
        lists = item.get("lists") or {}
        content = item.get("descriptionPlain") or item.get("description", "")
        jobs.append({
            "title": item.get("text", ""),
            "company": source.get("name", company),
            "city": item.get("categories", {}).get("location") or source.get("default_city", "Global"),
            "description": clean_html(content),
            "source_url": item.get("hostedUrl", ""),
            "department": item.get("categories", {}).get("team", ""),
            "source_name": source.get("name", company),
            "source_type": "lever",
            "industry": source.get("industry", ""),
            "raw_id": str(item.get("id", "")),
            "requirements": flatten_lists(lists),
        })
    return jobs


def classify_job(job: Dict) -> List[str]:
    title_dept = " ".join([job.get("title", ""), job.get("department", "")]).lower()
    description = (job.get("description", "") or "")[:3000].lower()
    categories = []
    for category, keywords in CATEGORY_RULES.items():
        score = 0
        for keyword in keywords:
            keyword = keyword.lower()
            if keyword in title_dept:
                score += 3
            elif len(keyword) > 2 and keyword in description:
                score += 1
        if score >= 2:
            categories.append(category)
    return categories


def to_dataset_job(job: Dict, category: str) -> Dict:
    now = datetime.now(timezone.utc).isoformat()
    title = job.get("title", "").strip() or "未命名岗位"
    description = job.get("description", "").strip()
    source_url = job.get("source_url", "")
    content_hash = hashlib.sha1(
        f"{source_url}|{title}|{job.get('company', '')}".encode("utf-8")
    ).hexdigest()[:12]

    return {
        "title": title,
        "company": job.get("company", "公开招聘源"),
        "city": job.get("city") or "Global",
        "salary": extract_salary(description) or "以官网为准",
        "experience": extract_experience(description),
        "education": extract_education(description),
        "tags": extract_tags(job),
        "description": summarize_description(description) or title,
        "requirements": extract_requirements(description),
        "source": "public_ats",
        "source_type": "public_ats_crawl",
        "ats_provider": job.get("source_type", ""),
        "category": category,
        "department": job.get("department", ""),
        "source_url": source_url,
        "crawled_at": now,
        "content_hash": content_hash,
        "data_note": "公开公司招聘页自动采集结果，使用前建议核验原始页面",
    }


def searchable_text(job: Dict) -> str:
    return " ".join([
        job.get("title", ""),
        job.get("department", ""),
        job.get("description", "")[:3000],
    ]).lower()


def extract_tags(job: Dict) -> List[str]:
    text = searchable_text(job)
    tags = []
    for tag, keywords in TAG_RULES.items():
        if any(keyword.lower() in text for keyword in keywords):
            tags.append(tag)
    if not tags:
        department = job.get("department")
        if department:
            tags.append(department[:24])
    return tags[:8] or ["官网岗位", "待核验"]


def extract_salary(text: str) -> str:
    patterns = [
        r"\$\d+(?:,\d{3})?\s*[-–]\s*\$?\d+(?:,\d{3})?",
        r"\d+\s*[-~到]\s*\d+\s*[kK]",
        r"\d+\s*[kK]\s*[-~到]\s*\d+\s*[kK]",
        r"\d+\s*[-~到]\s*\d+\s*元\s*/?\s*(天|日|月)?",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return match.group(0).strip()
    return ""


def extract_experience(text: str) -> str:
    lowered = text.lower()
    if any(term in lowered for term in ["intern", "internship", "graduate", "new grad", "entry level"]):
        return "应届生/实习"
    match = re.search(r"(\d+)\+?\s+years?", lowered)
    if match:
        years = int(match.group(1))
        if years <= 1:
            return "1年以下"
        if years <= 3:
            return "1-3年"
        if years <= 5:
            return "3-5年"
        return "5年以上"
    return "以官网为准"


def extract_education(text: str) -> str:
    lowered = text.lower()
    if "phd" in lowered or "doctorate" in lowered:
        return "博士"
    if "master" in lowered or "mba" in lowered:
        return "硕士"
    if "bachelor" in lowered or "degree" in lowered:
        return "本科"
    return "以官网为准"


def extract_requirements(text: str) -> List[str]:
    lines = [
        line.strip(" -•\t")
        for line in re.split(r"[\n\r]+", text)
        if line.strip()
    ]
    useful = [
        line for line in lines
        if 12 <= len(line) <= 180 and not line.lower().startswith(("about ", "who we are"))
    ]
    return useful[:8]


def summarize_description(text: str) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    return text[:260]


def extract_all_categories(data: Dict[str, List[Dict]]) -> Dict[str, int]:
    return {category: len(jobs) for category, jobs in data.items()}


def join_names(items: Iterable[Dict]) -> str:
    names = [str(item.get("name", "")).strip() for item in items or [] if item.get("name")]
    return " / ".join(names)


def clean_html(value: str) -> str:
    value = html.unescape(value or "")
    soup = BeautifulSoup(value, "html.parser")
    return soup.get_text("\n", strip=True)


def flatten_lists(lists: Dict) -> List[str]:
    items = []
    for value in (lists or {}).values():
        if isinstance(value, list):
            for item in value:
                text = item.get("text") if isinstance(item, dict) else str(item)
                if text:
                    items.append(clean_html(text))
    return items[:12]


def dedupe_dataset(data: Dict[str, List[Dict]]) -> Dict[str, List[Dict]]:
    deduped: Dict[str, List[Dict]] = {}
    for category, jobs in data.items():
        seen = set()
        bucket = deduped.setdefault(category, [])
        for job in jobs:
            key = (category, job.get("source_url"), job.get("title"), job.get("company"))
            if key in seen:
                continue
            seen.add(key)
            bucket.append(job)
    return deduped


def write_output(data: Dict[str, List[Dict]], output_path: str = DEFAULT_OUTPUT_PATH) -> None:
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def summarize(data: Dict[str, List[Dict]]) -> str:
    total = sum(len(jobs) for jobs in data.values())
    parts = [f"{category}: {len(jobs)}" for category, jobs in data.items()]
    return f"共 {total} 条（{'; '.join(parts)}）"


async def async_main(args: argparse.Namespace) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    sources = load_sources(args.sources)
    if args.company:
        wanted = {item.strip().lower() for item in args.company.split(",") if item.strip()}
        sources = [source for source in sources if source.get("name", "").lower() in wanted]
    if not sources:
        print("没有可用采集源")
        return 1

    data = await crawl_sources(
        sources=sources,
        timeout=args.timeout,
        per_source_limit=args.limit,
    )
    if args.category:
        data = {args.category: data.get(args.category, [])}

    print(summarize(data))

    if args.dry_run:
        print(json.dumps(data, ensure_ascii=False, indent=2)[:5000])
        return 0 if data else 2

    if not data or not any(data.values()):
        print("没有采集到可写入的数据，已保留原文件")
        return 2

    write_output(data, args.output)
    print(f"已写入: {args.output}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="采集主流转行岗位公开源并更新本地岗位库")
    parser.add_argument("--sources", default=DEFAULT_SOURCES_PATH, help="采集源配置 JSON")
    parser.add_argument("--output", default=DEFAULT_OUTPUT_PATH, help="输出 JSON")
    parser.add_argument("--company", default="", help="只采集指定公司，可逗号分隔，如 Airbnb,Stripe")
    parser.add_argument("--category", default="", help="只输出某个岗位方向，如 产品经理")
    parser.add_argument("--limit", type=int, default=None, help="每家公司最多读取多少原始岗位")
    parser.add_argument("--timeout", type=int, default=30, help="单个来源请求超时秒数")
    parser.add_argument("--dry-run", action="store_true", help="只预览，不写入文件")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return asyncio.run(async_main(args))


if __name__ == "__main__":
    raise SystemExit(main())
