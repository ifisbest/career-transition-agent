from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from typing import List, Optional
import os
from dotenv import load_dotenv

from .scraper.datasource import fetch_jobs
from .agent.report_engine import generate_report as build_report

load_dotenv()

import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("main")

app = FastAPI(title="当一个文科生决定转行", version="1.0.0")

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class UserProfile(BaseModel):
    major: str
    degree: str
    status: str
    cities: List[str]
    experience: str = ""
    skills: List[str]
    tools: List[str] = []
    portfolio: str = ""
    interests: List[str]
    target_job: str = ""
    opportunity_text: str = ""
    study_months: str


class ReportResponse(BaseModel):
    report: str
    data_source: str = "mock"   # "boss"/"dataset"=真实数据, "mock"=演示数据
    data_source_label: str = ""
    source_note: str = ""
    is_real_data: bool = False
    job_count: int = 0
    related_jobs: List[dict] = Field(default_factory=list)
    ai_generated: bool = True
    ai_model: str = "deepseek-chat"


@app.post("/api/generate-report", response_model=ReportResponse)
async def generate_report(profile: UserProfile):
    try:
        # 确定目标岗位
        target_job = profile.target_job or profile.interests[0]
        target_city = profile.cities[0] if profile.cities else ""

        # 获取招聘数据：优先真实(BOSS)，失败自动回退 Mock
        all_jobs, meta = await fetch_jobs(
            keyword=target_job,
            city=target_city,
            limit=30,
            interests=profile.interests,
            opportunity_text=profile.opportunity_text,
        )

        if not all_jobs:
            raise HTTPException(status_code=503, detail="暂时无法获取招聘数据，请稍后重试")

        logger.info(f"数据来源: {meta['source']} (real={meta['real']}, {meta['count']} 条)")

        # 生成报告：必须由 DeepSeek 生成；失败则返回错误，不使用模板报告
        report, rmeta = await build_report(profile, all_jobs)
        related_jobs = [
            {
                "title": job.get("title", "未知岗位"),
                "company": job.get("company", "未知来源"),
                "city": job.get("city", "城市未标注"),
                "salary": job.get("salary", "薪资未标注"),
                "experience": job.get("experience", "经验不限"),
                "tags": job.get("tags", [])[:4],
            }
            for job in all_jobs[:4]
        ]

        return ReportResponse(
            report=report,
            data_source=meta["source"],
            data_source_label=meta.get("label", meta["source"]),
            source_note=meta.get("note", ""),
            is_real_data=meta["real"],
            job_count=meta["count"],
            related_jobs=related_jobs,
            ai_generated=rmeta["ai"],
            ai_model=rmeta["model"],
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生成报告失败: {str(e)}")


@app.get("/health")
async def health_check():
    return {"status": "ok"}


@app.get("/api/datasource-status")
async def datasource_status():
    """
    查看真实数据源(BOSS)的可用状态。
    前端可据此展示"真实数据/演示数据"提示，部署后也便于排查登录态。
    """
    from .scraper.boss import BOSS_ENABLED, BossScraper
    from .scraper.industry_opportunity import available_industry_categories
    if not BOSS_ENABLED:
        return {
            "enabled": False,
            "authenticated": False,
            "mode": "dataset",
            "industry_opportunity_pack": available_industry_categories(),
        }
    try:
        authed = await BossScraper()._is_authenticated()
    except Exception:
        authed = False
    return {
        "enabled": True,
        "authenticated": authed,
        "mode": "boss" if authed else "dataset",
        "industry_opportunity_pack": available_industry_categories(),
    }


# 静态文件托管（前端）
app.mount(
    "/assets",
    StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static", "assets")),
    name="assets",
)


@app.get("/")
async def serve_frontend():
    """返回前端页面"""
    return FileResponse(os.path.join(os.path.dirname(__file__), "static", "index.html"))


# 如果静态文件中有其他资源（CSS/JS），也可以挂载整个目录
# app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static")), name="static")
