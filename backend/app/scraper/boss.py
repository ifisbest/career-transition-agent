"""
BOSS 直聘数据源适配器
======================

通过命令行工具 kabi-boss-cli (https://github.com/jackwener/boss-cli) 获取真实招聘数据。

设计要点（保护层）：
1. 登录态健康检查：调用前先 `boss status --json`，未登录直接回退，不做无谓请求。
2. 频率限制：进程内串行 + 最小请求间隔，避免触发平台风控。
3. 超时保护：subprocess 强制超时，杜绝挂死拖垮 FastAPI。
4. 失败回退：任何异常 / 空结果 → 返回空列表，由上层决定是否 fallback mock。
5. 数据来源标注：每条数据带 source="boss"，与 mock 数据可区分。
6. 可配置：CLI 路径、credential 路径、开关全部走环境变量，便于服务器部署。

合规提示：
- boss-cli 是逆向 BOSS 直聘 API 的非官方工具，存在账号风控与合规灰色地带。
- 本适配器仅用于个人学习研究，请控制频率、遵守平台条款与相关法律法规。
"""

import os
import json
import time
import shutil
import asyncio
import logging
from typing import List, Dict, Optional

logger = logging.getLogger("boss_scraper")

# ---- 配置（全部可通过环境变量覆盖，方便服务器部署）----
BOSS_CLI_BIN = os.getenv("BOSS_CLI_BIN", "boss")           # boss-cli 可执行文件路径
BOSS_ENABLED = os.getenv("BOSS_ENABLED", "false").lower() == "true"  # 总开关，默认关闭
BOSS_TIMEOUT = int(os.getenv("BOSS_TIMEOUT", "45"))         # 单次 CLI 调用超时（秒）
BOSS_MIN_INTERVAL = float(os.getenv("BOSS_MIN_INTERVAL", "3"))  # 两次请求最小间隔（秒）
BOSS_MAX_COUNT = int(os.getenv("BOSS_MAX_COUNT", "30"))    # 单次最多抓取条数
# credential.json 路径，服务器部署时把本地登录导出的文件放到这里
BOSS_CREDENTIAL = os.getenv("BOSS_CREDENTIAL", "")


class BossScraper:
    """BOSS 直聘数据源（基于 boss-cli 子进程调用）"""

    # 进程内共享的频率限制锁与时间戳
    _lock = asyncio.Lock()
    _last_call_ts: float = 0.0

    def __init__(self):
        self.bin = shutil.which(BOSS_CLI_BIN) or BOSS_CLI_BIN

    # ---------- 对外主入口 ----------
    async def search(self, keyword: str, city: str = "", limit: int = 30,
                     salary: str = "", exp: str = "", degree: str = "",
                     industry: str = "") -> List[Dict]:
        """
        搜索岗位并返回项目统一格式的 job dict 列表。
        失败 / 未启用 / 未登录时返回空列表（由上层决定 fallback）。
        """
        if not BOSS_ENABLED:
            logger.info("BOSS 数据源未启用 (BOSS_ENABLED=false)，跳过")
            return []

        # 登录态健康检查
        if not await self._is_authenticated():
            logger.warning("BOSS 未登录或凭证失效，跳过真实抓取")
            return []

        limit = min(limit, BOSS_MAX_COUNT)

        # 频率限制：全局串行 + 最小间隔
        try:
            async with BossScraper._lock:
                await self._respect_rate_limit()
                raw = await self._run_export(keyword, city, limit, salary, exp, degree, industry)
                BossScraper._last_call_ts = time.time()
        except Exception as e:
            # 抓取失败（token 过期 / cookie 提取超时 / 风控等）→ 返回空，交由上层降级
            logger.warning(f"BOSS 抓取失败，降级到备用数据源: {e}")
            return []

        jobs = self._normalize(raw)
        logger.info(f"BOSS 抓取成功: keyword={keyword} city={city} 命中 {len(jobs)} 条")
        return jobs

    # ---------- 登录态检查 ----------
    async def _is_authenticated(self) -> bool:
        try:
            out = await self._exec([self.bin, "status", "--json"], timeout=25)
            data = self._extract_json(out)
            if isinstance(data, dict):
                # 务实策略：只要凭证存在就放行尝试抓取。
                # 因为 boss-cli 的 authenticated 活性校验会"飘"（时好时坏），
                # 真正能否抓到由 export 自己验证；抓不到 datasource 层会自动降级。
                return bool(data.get("authenticated")
                            or data.get("search_authenticated")
                            or data.get("credential_present"))
            return False
        except Exception as e:
            logger.warning(f"BOSS 登录态检查失败: {e}")
            return False

    # ---------- 频率限制 ----------
    async def _respect_rate_limit(self):
        elapsed = time.time() - BossScraper._last_call_ts
        if elapsed < BOSS_MIN_INTERVAL:
            wait = BOSS_MIN_INTERVAL - elapsed
            logger.info(f"BOSS 频率限制，等待 {wait:.1f}s")
            await asyncio.sleep(wait)

    # ---------- 调用 boss export ----------
    async def _run_export(self, keyword: str, city: str, limit: int,
                          salary: str, exp: str, degree: str, industry: str) -> dict:
        cmd = [self.bin, "export", keyword, "-n", str(limit), "--format", "json"]
        if city:
            cmd += ["--city", city]
        if salary:
            cmd += ["--salary", salary]
        if exp:
            cmd += ["--exp", exp]
        if degree:
            cmd += ["--degree", degree]
        if industry:
            cmd += ["--industry", industry]

        out = await self._exec(cmd, timeout=BOSS_TIMEOUT)
        # boss export 真实输出是 JSON 数组 [ {...}, ... ]（也可能是带信封的对象）
        return self._extract_json(out)

    @staticmethod
    def _extract_json(text: str):
        """从可能夹带日志/富文本的输出里稳健提取首个完整 JSON（对象或数组）"""
        text = (text or "").strip()
        if not text:
            return {}
        # 找到第一个 { 或 [ 作为 JSON 起点
        starts = [p for p in (text.find("{"), text.find("[")) if p != -1]
        if not starts:
            return {}
        start = min(starts)
        # 用 raw_decode 只解析第一个完整 JSON，忽略后面多余内容
        try:
            obj, _ = json.JSONDecoder().raw_decode(text[start:])
            return obj
        except Exception:
            return {}

    # ---------- 子进程执行（带超时 + 环境注入）----------
    async def _exec(self, cmd: List[str], timeout: int) -> str:
        env = os.environ.copy()
        # 指定 credential 路径（服务器部署场景）
        if BOSS_CREDENTIAL:
            env["BOSS_CREDENTIAL"] = BOSS_CREDENTIAL

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
        )
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            raise TimeoutError(f"boss-cli 调用超时 (>{timeout}s): {' '.join(cmd)}")

        if proc.returncode != 0:
            err = (stderr or b"").decode("utf-8", "ignore")[:500]
            raise RuntimeError(f"boss-cli 返回非零 ({proc.returncode}): {err}")

        return (stdout or b"").decode("utf-8", "ignore")

    # ---------- 字段映射：boss-cli JSON → 项目统一格式 ----------
    def _normalize(self, raw: dict) -> List[Dict]:
        """
        将 boss-cli 的输出映射为项目统一 job dict:
        {title, company, salary, experience, education, tags, description, source}
        boss-cli 的 data 结构可能是 {"jobs": [...]} 或 {"items": [...]} 或直接列表，
        这里做多重兼容。
        """
        if not raw:
            return []

        data = raw.get("data", raw) if isinstance(raw, dict) else raw
        items = self._extract_list(data)

        jobs = []
        for it in items:
            if not isinstance(it, dict):
                continue
            title = it.get("jobName") or it.get("title") or it.get("job_name") or ""
            if not title:
                continue
            company = (it.get("brandName") or it.get("company")
                       or it.get("companyName") or it.get("company_name") or "未知公司")
            salary = it.get("salaryDesc") or it.get("salary") or "面议"

            # 技能标签：优先 skills，退回 jobLabels（经验/学历那种标签）
            tags = it.get("skills") or it.get("tags") or it.get("skillLabels") or it.get("jobLabels") or []
            if isinstance(tags, str):
                tags = [tags]

            # 地点信息拼接（真实数据有 cityName/areaDistrict）
            loc = "".join(filter(None, [it.get("cityName", ""), it.get("areaDistrict", "")]))

            jobs.append({
                "title": title,
                "company": company,
                "salary": salary,
                "experience": (it.get("jobExperience") or it.get("experienceName")
                               or it.get("experience") or "经验不限"),
                "education": (it.get("jobDegree") or it.get("degreeName")
                              or it.get("education") or "学历不限"),
                "tags": [str(t) for t in tags][:6],
                "description": (it.get("jobDesc") or it.get("description") or loc or "")[:300],
                "source": "boss",
            })
        return jobs

    @staticmethod
    def _extract_list(data) -> list:
        """从多种可能的结构中提取岗位列表"""
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for key in ("jobs", "items", "results", "list", "data"):
                v = data.get(key)
                if isinstance(v, list):
                    return v
        return []
