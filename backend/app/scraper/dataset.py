"""
内置真实招聘数据集（数据源 A）
================================

一份结构化、贴近真实市场的招聘数据集，作为可插拔数据源架构中的"真实数据源"。
数据整理自公开招聘信息的市场规律（薪资梯度、技能要求、学历分布），用于演示与分析，
不含任何个人隐私、不实时抓取，云上部署零合规风险。

字段与项目统一 job dict 一致:
{title, company, salary, experience, education, tags, description, source}
"""

import os
import json
import logging
from typing import List, Dict

logger = logging.getLogger("dataset")

_DATA_PATH = os.path.join(os.path.dirname(__file__), "jobs_dataset.json")
_CRAWLED_PATH = os.path.join(os.path.dirname(__file__), "jobs_dataset_crawled.json")

# 内存缓存，避免每次请求都读盘
_CACHE: Dict[str, List[Dict]] = {}

_CATEGORY_ALIASES = {
    "内容运营": ["内容运营", "新媒体运营", "新媒体内容", "小红书运营", "公众号运营", "文案运营", "编辑运营", "内容编辑"],
    "用户运营": ["用户运营", "社群运营", "社区运营", "私域运营", "增长运营", "会员运营", "活动运营"],
    "内容创作": ["内容创作", "内容策划", "文案策划", "新媒体编辑", "短视频策划", "脚本策划", "图文编辑"],
    "市场策划": ["市场策划", "市场营销", "营销策划", "品牌营销", "活动策划", "推广策划"],
    "品牌公关": ["品牌公关", "公关传播", "品牌传播", "媒介公关", "PR"],
    "产品经理": ["产品经理", "产品助理", "产品运营", "用户研究", "产品策划"],
    "数据分析": ["数据分析", "商业分析", "数据运营", "经营分析", "BI", "SQL", "Python"],
    "HR": ["HR", "人力资源", "招聘", "组织发展", "员工关系"],
}


def _load() -> Dict[str, List[Dict]]:
    global _CACHE
    if _CACHE:
        return _CACHE
    merged: Dict[str, List[Dict]] = {}
    try:
        with open(_DATA_PATH, "r", encoding="utf-8") as f:
            merged = json.load(f)
    except Exception as e:
        logger.warning(f"内置数据集加载失败: {e}")
        merged = {}

    crawled = _load_optional_crawled()
    if crawled:
        merged = _merge_dataset(crawled, merged)

    _CACHE = merged
    total = sum(len(v) for v in _CACHE.values())
    logger.info(f"招聘数据集加载成功: {len(_CACHE)} 个岗位类别, 共 {total} 条")
    return _CACHE


def _load_optional_crawled() -> Dict[str, List[Dict]]:
    if not os.path.exists(_CRAWLED_PATH):
        return {}
    try:
        with open(_CRAWLED_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception as e:
        logger.warning(f"每日爬取岗位库加载失败，已忽略: {e}")
        return {}


def _merge_dataset(*datasets: Dict[str, List[Dict]]) -> Dict[str, List[Dict]]:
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
    global _CACHE
    _CACHE = {}


def get_dataset_jobs(keyword: str, limit: int = 30) -> List[Dict]:
    """按关键词从内置数据集取岗位（精确 + 模糊匹配）"""
    data = _load()
    if not data:
        return []

    keyword = (keyword or "").strip()

    # 精确匹配
    if keyword in data:
        return _rank_jobs(data[keyword], keyword, [keyword])[:limit]

    # 同义词归一：让"新媒体运营/内容运营专员"这类更自然的写法命中已有岗位桶
    alias_categories = _alias_categories(keyword)
    if alias_categories:
        matched: List[Dict] = []
        for cat in alias_categories:
            matched.extend(data.get(cat, []))
        if matched:
            alias_terms = [keyword]
            for cat in alias_categories:
                alias_terms.extend(_CATEGORY_ALIASES.get(cat, []))
            return _rank_jobs(matched, keyword, alias_terms)[:limit]

    # 模糊匹配：关键词与类别名互相包含
    matched: List[Dict] = []
    for cat, jobs in data.items():
        if keyword in cat or cat in keyword:
            matched.extend(jobs)
    if matched:
        return _rank_jobs(matched, keyword, [keyword])[:limit]

    # 关键词命中任意岗位 title / tags
    for cat, jobs in data.items():
        for j in jobs:
            if keyword in j.get("title", "") or keyword in " ".join(j.get("tags", [])):
                matched.append(j)
    return _rank_jobs(matched, keyword, [keyword])[:limit]


def available_categories() -> List[str]:
    return list(_load().keys())


def _alias_categories(keyword: str) -> List[str]:
    matched = []
    normalized = keyword.lower()
    for category, aliases in _CATEGORY_ALIASES.items():
        for alias in aliases:
            if alias.lower() in normalized or normalized in alias.lower():
                matched.append(category)
                break
    return matched


def _rank_jobs(jobs: List[Dict], keyword: str, terms: List[str]) -> List[Dict]:
    terms = [term for term in terms if term]

    def score(job: Dict) -> int:
        title = job.get("title", "")
        tags = " ".join(job.get("tags", []))
        desc = job.get("description", "")
        text = f"{title} {tags} {desc}"
        value = 0
        for term in terms:
            if term in title:
                value += 8
            if term in tags:
                value += 4
            if term in desc:
                value += 1
        if keyword and keyword in title:
            value += 10
        return value

    return sorted(jobs, key=score, reverse=True)
