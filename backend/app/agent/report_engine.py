"""
报告生成编排层
==============

报告必须由真实大模型生成：
  - 配置了 LLM_API_KEY  → 调用 DeepSeek（个性化生成）
  - 未配置 / 调用失败    → 直接报错，不再回退模板

上层（main.py）只调用 generate_report()，不关心具体模型调用细节。
返回 (report_markdown, meta)，meta 说明报告由谁生成，前端可标注。
"""

import logging
from typing import List, Dict, Tuple

from .report_generator import ReportGenerator

logger = logging.getLogger("report_engine")


async def generate_report(profile, jobs: List[Dict]) -> Tuple[str, Dict]:
    llm = ReportGenerator()

    if not llm.is_available():
        raise RuntimeError("未配置 LLM_API_KEY，无法调用 DeepSeek 生成报告")

    try:
        report = await llm.generate(profile, jobs)
    except Exception as e:
        logger.exception("[报告] DeepSeek 调用失败")
        raise RuntimeError(f"DeepSeek 调用失败，未生成报告: {e}") from e

    if not report or not report.strip():
        raise RuntimeError("DeepSeek 返回空报告，未生成报告")

    logger.info(f"[报告] 由 DeepSeek 生成 (model={llm.model})")
    return report, {"engine": "deepseek", "ai": True, "model": llm.model}
