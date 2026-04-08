from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Optional
import os
from dotenv import load_dotenv

from .scraper.mock_data import get_mock_jobs
from .agent.mock_report_generator import MockReportGenerator

load_dotenv()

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
    study_months: str


class ReportResponse(BaseModel):
    report: str


# 初始化组件（MVP阶段使用Mock生成器）
report_gen = MockReportGenerator(api_key=os.getenv("KIMI_API_KEY"))


@app.post("/api/generate-report", response_model=ReportResponse)
async def generate_report(profile: UserProfile):
    try:
        # 确定目标岗位
        target_job = profile.target_job or profile.interests[0]

        # 获取Mock招聘数据（MVP阶段使用预设数据）
        all_jobs = get_mock_jobs(target_job, limit=30)

        if not all_jobs:
            raise HTTPException(status_code=503, detail="暂时无法获取招聘数据，请稍后重试")

        # 生成报告
        report = await report_gen.generate(profile, all_jobs)

        return ReportResponse(report=report)

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生成报告失败: {str(e)}")


@app.get("/health")
async def health_check():
    return {"status": "ok"}


# 静态文件托管（前端）
@app.get("/")
async def serve_frontend():
    """返回前端页面"""
    return FileResponse(os.path.join(os.path.dirname(__file__), "static", "index.html"))


# 如果静态文件中有其他资源（CSS/JS），也可以挂载整个目录
# app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static")), name="static")
