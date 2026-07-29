"""
小众行业机会包（数据源 B）
========================

公司官网招聘页更适合产品、运营、数据分析这类标准岗位；剧场场务、
音乐剧演员、短剧演员等方向更像"行业机会"，常见来源是剧院/剧组/
制作公司/选角工作室的公开招募公告。

这个模块提供两类输入：
1. 预先整理的行业机会样本，保证演示稳定；
2. 用户粘贴的一条招募公告/JD，用于做针对性匹配与风险提示。
"""

import json
import logging
import os
import re
from typing import Dict, List, Optional, Sequence

logger = logging.getLogger("industry_opportunity")

_DATA_PATH = os.path.join(os.path.dirname(__file__), "industry_opportunities.json")
_CRAWLED_PATH = os.path.join(os.path.dirname(__file__), "industry_opportunities_crawled.json")
_CACHE: Dict[str, List[Dict]] = {}

NICHE_ALIASES: Dict[str, List[str]] = {
    "剧场场务": ["剧场场务", "场务", "剧场", "舞台监督", "舞台管理", "演出执行", "剧务", "剧院运营"],
    "音乐剧演员": ["音乐剧演员", "音乐剧", "演员", "试镜", "卡司", "ensemble", "声乐", "舞蹈"],
    "短剧演员": ["短剧演员", "短剧", "短视频演员", "出镜演员", "选角", "MCN", "竖屏剧", "微短剧"],
}

BROAD_NICHE_TERMS = ["演员", "试镜", "选角", "舞台"]

RISK_TERMS = [
    "收费",
    "培训费",
    "模卡费",
    "押金",
    "保证录用",
    "包过",
    "无经验高薪",
    "先交",
    "贷款",
    "分期",
    "刷流水",
    "私聊转账",
]

SKILL_TERMS = [
    "写作",
    "沟通",
    "执行",
    "统筹",
    "排练",
    "舞台",
    "灯光",
    "音响",
    "道具",
    "服化",
    "声乐",
    "台词",
    "形体",
    "舞蹈",
    "表演",
    "镜头感",
    "短视频",
    "剪映",
    "普通话",
    "英语",
    "项目管理",
]


def _load() -> Dict[str, List[Dict]]:
    global _CACHE
    if _CACHE:
        return _CACHE
    merged: Dict[str, List[Dict]] = {}
    try:
        with open(_DATA_PATH, "r", encoding="utf-8") as f:
            merged = json.load(f)
    except Exception as e:
        logger.warning(f"行业机会包加载失败: {e}")
        merged = {}

    crawled = _load_optional_crawled()
    if crawled:
        merged = _merge_opportunity_data(merged, crawled)

    _CACHE = merged
    total = sum(len(v) for v in _CACHE.values())
    logger.info(f"行业机会包加载成功: {len(_CACHE)} 个方向, 共 {total} 条")
    return _CACHE


def _load_optional_crawled() -> Dict[str, List[Dict]]:
    if not os.path.exists(_CRAWLED_PATH):
        return {}
    try:
        with open(_CRAWLED_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            logger.warning("爬取机会库格式不是 dict，已忽略")
            return {}
        return data
    except Exception as e:
        logger.warning(f"爬取机会库加载失败，已忽略: {e}")
        return {}


def _merge_opportunity_data(*datasets: Dict[str, List[Dict]]) -> Dict[str, List[Dict]]:
    merged: Dict[str, List[Dict]] = {}
    seen = set()
    for data in datasets:
        for category, jobs in (data or {}).items():
            bucket = merged.setdefault(category, [])
            for job in jobs or []:
                key = (
                    category,
                    job.get("source_url") or "",
                    job.get("title") or "",
                    job.get("company") or "",
                    job.get("city") or "",
                )
                if key in seen:
                    continue
                seen.add(key)
                bucket.append(job)
    return merged


def reload_cache() -> None:
    """清空内存缓存，供采集脚本写入新数据后本地验证使用。"""
    global _CACHE
    _CACHE = {}


def _terms(keyword: str, interests: Optional[Sequence[str]] = None) -> List[str]:
    raw = [keyword or ""]
    raw.extend(interests or [])
    joined = " ".join(raw)

    terms = [item.strip() for item in raw if item and item.strip()]
    for category, aliases in NICHE_ALIASES.items():
        if category in joined or any(alias in joined for alias in aliases):
            terms.append(category)
            terms.extend(aliases)
    return list(dict.fromkeys(terms))


def is_industry_direction(keyword: str, interests: Optional[Sequence[str]] = None) -> bool:
    text = " ".join([keyword or "", *(interests or [])])
    return (
        any(alias in text for aliases in NICHE_ALIASES.values() for alias in aliases)
        or any(term in text for term in BROAD_NICHE_TERMS)
    )


def _matched_categories(keyword: str, interests: Optional[Sequence[str]] = None) -> List[str]:
    text = " ".join([keyword or "", *(interests or [])])
    return [
        category
        for category, aliases in NICHE_ALIASES.items()
        if category in text
        or any(alias in text for alias in aliases if alias not in BROAD_NICHE_TERMS)
    ]


def _score(job: Dict, terms: Sequence[str], city: str = "") -> int:
    text = " ".join([
        job.get("category", ""),
        job.get("title", ""),
        job.get("company", ""),
        job.get("description", ""),
        " ".join(job.get("tags", [])),
    ])
    score = 0
    for term in terms:
        if term and term in text:
            score += 4 if term in NICHE_ALIASES else 2
    if city and (city in job.get("city", "") or job.get("city", "") in city):
        score += 2
    return score


def get_industry_opportunities(
    keyword: str,
    city: str = "",
    limit: int = 30,
    interests: Optional[Sequence[str]] = None,
) -> List[Dict]:
    """按目标方向从小众行业机会包中取样本。"""
    data = _load()
    if not data:
        return []

    terms = _terms(keyword, interests)
    if not terms:
        return []

    exact_categories = _matched_categories(keyword, interests)
    matched: List[Dict] = []
    for category, jobs in data.items():
        if exact_categories:
            if category in exact_categories:
                matched.extend(jobs)
            continue

        category_terms = NICHE_ALIASES.get(category, [])
        if category in terms or any(term in category_terms for term in terms):
            matched.extend(jobs)
            continue

        for job in jobs:
            if _score(job, terms, city) > 0:
                matched.append(job)

    deduped = {}
    for job in matched:
        key = (job.get("title"), job.get("company"), job.get("city"))
        deduped[key] = job

    ranked = sorted(deduped.values(), key=lambda job: _score(job, terms, city), reverse=True)
    return ranked[:limit]


def build_user_opportunity(text: str, keyword: str = "", city: str = "") -> Optional[Dict]:
    """把用户粘贴的招募/JD文本整理成统一 job dict。"""
    clean = (text or "").strip()
    if not clean:
        return None

    lines = [line.strip() for line in clean.splitlines() if line.strip()]
    first_line = lines[0] if lines else ""
    title = first_line[:36] if first_line else keyword or "用户粘贴的招募公告"
    if len(first_line) > 36:
        title = f"{title}..."

    salary = _extract_salary(clean)
    detected_city = _extract_city(clean) or city or "以公告为准"
    tags = [term for term in SKILL_TERMS if term in clean][:8]
    risk_flags = [term for term in RISK_TERMS if term in clean]

    return {
        "title": f"用户粘贴公告：{title}",
        "company": "用户提供",
        "city": detected_city,
        "salary": salary or "以公告为准",
        "experience": "以公告为准",
        "education": "以公告为准",
        "tags": tags or ["待核验", "公告解析"],
        "description": clean[:1200],
        "requirements": lines[:8],
        "source": "user_paste",
        "source_type": "user_pasted_listing",
        "opportunity_type": "用户粘贴公告",
        "risk_level": "high" if risk_flags else "medium",
        "risk_flags": risk_flags,
        "source_url": "",
        "work_period": "以公告为准",
    }


def _extract_salary(text: str) -> str:
    patterns = [
        r"\d+\s*[-~到]\s*\d+\s*[kK]",
        r"\d+\s*[kK]\s*[-~到]\s*\d+\s*[kK]",
        r"\d+\s*[-~到]\s*\d+\s*元\s*/?\s*(天|日|场|月)?",
        r"\d+\s*元\s*/?\s*(天|日|场|月)",
        r"薪资[:：]?\s*[^，。；\n]{2,24}",
        r"报酬[:：]?\s*[^，。；\n]{2,24}",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(0).strip()
    return ""


def _extract_city(text: str) -> str:
    for city in ["北京", "上海", "广州", "深圳", "杭州", "成都", "武汉", "南京", "西安", "重庆", "天津"]:
        if city in text:
            return city
    return ""


def available_industry_categories() -> List[str]:
    return list(_load().keys())
