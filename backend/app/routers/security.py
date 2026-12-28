from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import User
from app.schemas import DefenseModeRequest
from app.security import get_security_status, record_log, require_admin

router = APIRouter(prefix="/api/security", tags=["Web 安全攻防实验 (CVE-2024-22195)"])


@router.get("/status", summary="获取当前安全实验环境与 CVE-2024-22195 防御状态")
def security_status(request: Request):
    return get_security_status(request)


@router.post("/defense-mode", summary="管理员切换应用层防御策略（白名单校验 + CSP 响应头）")
def toggle_defense_mode(
    payload: DefenseModeRequest,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    settings.security_defense_enabled = payload.enabled
    mode_text = "开启【纵深防御模式】" if payload.enabled else "切换为【漏洞复现模式】"
    record_log(db, request, "TOGGLE_DEFENSE", f"管理员{mode_text}", user=admin)
    return {
        "message": f"已{mode_text}",
        "status": get_security_status(request),
    }
