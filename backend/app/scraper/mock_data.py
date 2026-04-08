"""Mock招聘数据 - 用于MVP演示"""

MOCK_JOBS = {
    "内容运营": [
        {"title": "内容运营专员", "company": "字节跳动", "salary": "10K-15K", "experience": "1-3年", "education": "本科", "tags": ["文案策划", "数据分析", "热点追踪"], "description": "负责抖音生态内容运营，需要文案能力和数据敏感度", "source": "mock"},
        {"title": "新媒体运营", "company": "小红书", "salary": "8K-13K", "experience": "应届生", "education": "本科", "tags": ["内容创作", "社区运营", "图文编辑"], "description": "负责生活方式类目内容运营，有写作基础优先", "source": "mock"},
        {"title": "内容运营", "company": "网易", "salary": "9K-14K", "experience": "1-3年", "education": "本科", "tags": ["文案写作", "内容策划", "用户增长"], "description": "负责网易云音乐内容板块运营", "source": "mock"},
        {"title": "新媒体内容运营", "company": "知乎", "salary": "11K-16K", "experience": "1-3年", "education": "本科", "tags": ["文字功底", "热点敏感度", "数据分析"], "description": "负责知乎热点话题运营，需要文字功底和网感", "source": "mock"},
        {"title": "内容运营助理", "company": "美团", "salary": "7K-10K", "experience": "应届生", "education": "本科", "tags": ["文案撰写", "活动策划", "跨部门沟通"], "description": "协助运营团队完成内容生产与发布", "source": "mock"},
        {"title": "公众号运营", "company": "某自媒体", "salary": "6K-9K", "experience": "经验不限", "education": "大专", "tags": ["公众号排版", "选题策划", "粉丝运营"], "description": "负责公众号日常运营，从0到1搭建", "source": "mock"},
        {"title": "短视频内容运营", "company": "快手", "salary": "12K-18K", "experience": "1-3年", "education": "本科", "tags": ["短视频策划", "脚本撰写", "数据分析"], "description": "负责短视频内容策划与运营", "source": "mock"},
        {"title": "内容运营实习生", "company": "腾讯", "salary": "150-200/天", "experience": "在校生", "education": "本科", "tags": ["文案能力", "学习能力", "执行力"], "description": "协助内容运营团队完成日常工作", "source": "mock"},
    ],
    "产品经理": [
        {"title": "产品经理", "company": "阿里巴巴", "salary": "15K-25K", "experience": "1-3年", "education": "本科", "tags": ["需求分析", "产品设计", "数据分析"], "description": "负责淘宝某业务线产品规划与设计", "source": "mock"},
        {"title": "产品助理", "company": "京东", "salary": "8K-12K", "experience": "应届生", "education": "本科", "tags": ["逻辑思维", "文档撰写", "沟通协调"], "description": "协助产品经理完成需求文档和项目跟进", "source": "mock"},
        {"title": "C端产品经理", "company": "拼多多", "salary": "18K-28K", "experience": "3-5年", "education": "本科", "tags": ["用户研究", "数据驱动", "增长策略"], "description": "负责用户增长相关产品", "source": "mock"},
        {"title": "B端产品经理", "company": "钉钉", "salary": "16K-26K", "experience": "1-3年", "education": "本科", "tags": ["业务理解", "产品设计", "项目管理"], "description": "负责企业级产品功能设计", "source": "mock"},
        {"title": "策略产品经理", "company": "百度", "salary": "20K-35K", "experience": "3-5年", "education": "本科", "tags": ["策略设计", "算法理解", "数据分析"], "description": "负责搜索推荐策略优化", "source": "mock"},
    ],
    "用户运营": [
        {"title": "用户运营", "company": "滴滴", "salary": "9K-14K", "experience": "1-3年", "education": "本科", "tags": ["用户增长", "活动策划", "数据分析"], "description": "负责司机/乘客端用户运营", "source": "mock"},
        {"title": "用户运营专员", "company": "携程", "salary": "8K-12K", "experience": "应届生", "education": "本科", "tags": ["用户沟通", "服务意识", "Excel"], "description": "负责用户生命周期管理", "source": "mock"},
        {"title": "社群运营", "company": "完美日记", "salary": "7K-11K", "experience": "1-3年", "education": "大专", "tags": ["社群管理", "内容输出", "用户活跃"], "description": "负责私域社群运营与转化", "source": "mock"},
        {"title": "会员运营", "company": "奈雪的茶", "salary": "8K-13K", "experience": "1-3年", "education": "本科", "tags": ["会员体系", "活动策划", "数据分析"], "description": "负责会员体系搭建与运营", "source": "mock"},
    ],
    "市场策划": [
        {"title": "市场专员", "company": "元气森林", "salary": "8K-12K", "experience": "应届生", "education": "本科", "tags": ["文案策划", "活动执行", "社媒运营"], "description": "负责品牌推广与市场活动策划", "source": "mock"},
        {"title": "品牌策划", "company": "喜茶", "salary": "10K-15K", "experience": "1-3年", "education": "本科", "tags": ["品牌思维", "创意策划", "文案能力"], "description": "负责品牌传播方案策划", "source": "mock"},
        {"title": "营销策划", "company": "瑞幸咖啡", "salary": "9K-14K", "experience": "1-3年", "education": "本科", "tags": ["营销策划", "数据分析", "项目管理"], "description": "负责线上营销活动策划", "source": "mock"},
        {"title": "活动策划", "company": "泡泡玛特", "salary": "8K-13K", "experience": "1-3年", "education": "本科", "tags": ["活动策划", "创意能力", "执行落地"], "description": "负责线下活动策划与执行", "source": "mock"},
    ],
    "数据分析": [
        {"title": "数据分析师", "company": "美团", "salary": "12K-18K", "experience": "1-3年", "education": "本科", "tags": ["SQL", "Excel", "数据可视化"], "description": "负责业务数据分析与报表制作", "source": "mock"},
        {"title": "商业分析师", "company": "饿了么", "salary": "15K-22K", "experience": "1-3年", "education": "本科", "tags": ["商业分析", "SQL", "Python"], "description": "负责商业策略数据分析", "source": "mock"},
        {"title": "运营数据分析", "company": "B站", "salary": "11K-16K", "experience": "应届生", "education": "本科", "tags": ["数据分析", "逻辑思维", "Excel"], "description": "协助运营团队完成数据分析工作", "source": "mock"},
    ],
    "HR": [
        {"title": "HR专员", "company": "华为", "salary": "8K-12K", "experience": "应届生", "education": "本科", "tags": ["沟通能力", "招聘流程", "逻辑思维"], "description": "负责招聘流程管理与候选人沟通", "source": "mock"},
        {"title": "招聘专员", "company": "小米", "salary": "9K-13K", "experience": "1-3年", "education": "本科", "tags": ["招聘技巧", "人才评估", "沟通能力"], "description": "负责技术人才招聘", "source": "mock"},
        {"title": "HRBP", "company": "字节跳动", "salary": "12K-18K", "experience": "1-3年", "education": "本科", "tags": ["业务理解", "沟通协调", "员工关系"], "description": "支持业务团队人力资源工作", "source": "mock"},
    ],
}


def get_mock_jobs(keyword: str, limit: int = 30) -> list:
    """获取Mock岗位数据"""
    # 精确匹配
    if keyword in MOCK_JOBS:
        jobs = MOCK_JOBS[keyword]
    else:
        # 模糊匹配
        matched = []
        for k, v in MOCK_JOBS.items():
            if keyword in k or k in keyword:
                matched.extend(v)
        jobs = matched if matched else MOCK_JOBS["内容运营"]  # 默认返回内容运营

    # 复制并添加随机性
    import random
    result = []
    for job in jobs[:limit]:
        job_copy = job.copy()
        # 随机微调薪资，看起来更真实
        result.append(job_copy)

    return result
