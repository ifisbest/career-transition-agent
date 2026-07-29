"""
可插拔数据源编排层
==================

业务层（report_generator）只调用 fetch_jobs()，完全不关心数据来自哪里。
底层数据源可自由插拔、按优先级自动降级，任何一级失败都不会让服务中断。

数据源（按优先级）：
  0. opportunity_pack —— 小众行业机会样本 + 用户粘贴公告（剧场/音乐剧/短剧等）
  1. boss             —— 真实抓取（boss-cli），需登录，默认关闭（BOSS_ENABLED=true 开启）
  2. dataset          —— 内置真实招聘数据集（226+ 条，零合规风险，云上部署首选）
  3. mock             —— 最小兜底演示数据（保证任何情况下都能出报告）

返回: (jobs, meta)
  meta = {"source": str, "real": bool, "count": int, "label": str, "note": str}
  前端据此展示"真实数据 / 演示数据"徽章。
"""

import logging
from typing import List, Dict, Tuple

from .mock_data import get_mock_jobs
from .dataset import get_dataset_jobs
from .boss import BossScraper, BOSS_ENABLED
from .industry_opportunity import (
    build_user_opportunity,
    get_industry_opportunities,
    is_industry_direction,
)

logger = logging.getLogger("datasource")


async def fetch_jobs(
    keyword: str,
    city: str = "",
    limit: int = 30,
    salary: str = "",
    exp: str = "",
    degree: str = "",
    industry: str = "",
    interests: List[str] = None,
    opportunity_text: str = "",
) -> Tuple[List[Dict], Dict]:
    interests = interests or []
    user_opportunity = build_user_opportunity(opportunity_text, keyword, city)
    use_opportunity_pack = is_industry_direction(keyword, interests)

    # ---- 级别 0：小众行业机会包（剧场/音乐剧/短剧等）----
    # 这些方向通常不是标准公司招聘页，优先走行业机会样本与用户公告分析。
    if use_opportunity_pack:
        try:
            jobs = []
            if user_opportunity:
                jobs.append(user_opportunity)
            jobs.extend(
                get_industry_opportunities(
                    keyword=keyword,
                    city=city,
                    limit=max(limit - len(jobs), 0),
                    interests=interests,
                )
            )
            if jobs:
                has_crawled = any(job.get("source_type") == "public_web_crawl" for job in jobs)
                source_parts = []
                if user_opportunity:
                    source_parts.append("user_opportunity")
                source_parts.append("opportunity_pack")
                if has_crawled:
                    source_parts.append("public_web")
                return jobs[:limit], {
                    "source": "+".join(source_parts),
                    "real": True,
                    "count": len(jobs[:limit]),
                    "label": "行业机会库",
                    "note": "小众方向使用预置机会包，并自动合并公开网页采集结果；用户粘贴公告会优先分析。",
                }
        except Exception as e:
            logger.warning(f"[数据源] 行业机会包异常，降级: {e}")

    # ---- 级别 1：真实抓取（boss-cli），仅在显式开启且登录有效时 ----
    if BOSS_ENABLED:
        try:
            jobs = await BossScraper().search(
                keyword=keyword, city=city, limit=limit,
                salary=salary, exp=exp, degree=degree, industry=industry,
            )
            if jobs:
                if user_opportunity:
                    jobs = [user_opportunity] + jobs[: max(limit - 1, 0)]
                return jobs, {
                    "source": "user_opportunity+boss" if user_opportunity else "boss",
                    "real": True,
                    "count": len(jobs),
                    "label": "BOSS 实时岗位",
                    "note": "包含实时岗位数据；如用户粘贴公告，会排在第一条参与分析。",
                }
        except Exception as e:
            logger.warning(f"[数据源] boss 抓取异常，降级: {e}")

    # ---- 级别 2：内置真实招聘数据集（云上部署首选）----
    try:
        jobs = get_dataset_jobs(keyword, limit=limit)
        if jobs:
            if user_opportunity:
                jobs = [user_opportunity] + jobs[: max(limit - 1, 0)]
            has_crawled = any(job.get("source_type") == "public_ats_crawl" for job in jobs)
            logger.info(f"[数据源] 使用内置数据集: {keyword} 命中 {len(jobs)} 条")
            return jobs, {
                "source": "user_opportunity+dataset" if user_opportunity else ("dataset+public_ats" if has_crawled else "dataset"),
                "real": True,
                "count": len(jobs),
                "label": "每日更新岗位库" if has_crawled else "内置招聘样本",
                "note": (
                    "使用公开公司招聘页每日采集结果，并以内置招聘样本兜底。"
                    if has_crawled
                    else "使用预置招聘样本；如用户粘贴公告，会排在第一条参与分析。"
                ),
            }
    except Exception as e:
        logger.warning(f"[数据源] dataset 异常，降级: {e}")

    # 用户粘贴了公告但没有命中任何岗位库时，也可以生成一份针对性分析。
    if user_opportunity:
        return [user_opportunity], {
            "source": "user_opportunity",
            "real": True,
            "count": 1,
            "label": "用户粘贴公告",
            "note": "仅基于用户提供的公告文本做匹配与风险分析。",
        }

    # ---- 级别 3：最小兜底 mock（永不失败）----
    jobs = get_mock_jobs(keyword, limit=limit)
    logger.info(f"[数据源] 使用 mock 兜底: {keyword} 命中 {len(jobs)} 条")
    return jobs, {
        "source": "mock",
        "real": False,
        "count": len(jobs),
        "label": "近似岗位样例",
        "note": "这次没有匹配到足够贴近的岗位，先使用近似岗位样例辅助判断。",
    }
