from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import OperationLog, User
from app.schemas import OperationLogOut
from app.security import get_current_user

router = APIRouter(prefix="/api/logs", tags=["用户操作记录审计"])


@router.get("", response_model=list[OperationLogOut], summary="查询操作审计日志")
def list_operation_logs(
    action: Optional[str] = Query(None, description="按操作类型筛选，如 LOGIN / CREATE_DOC"),
    keyword: Optional[str] = Query(None, description="按用户名、URI 或详情关键字搜索"),
    limit: int = Query(100, ge=1, le=500, description="返回条数上限"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(OperationLog)
    # 管理员可查看全平台操作日志，普通用户仅查看自己的操作记录
    if user.role != "admin":
        query = query.filter(OperationLog.user_id == user.id)
    if action:
        query = query.filter(OperationLog.action == action.strip())
    if keyword:
        like = f"%{keyword.strip()}%"
        query = query.filter(
            (OperationLog.username.like(like))
            | (OperationLog.uri.like(like))
            | (OperationLog.detail.like(like))
        )
    return query.order_by(OperationLog.created_at.desc(), OperationLog.id.desc()).limit(limit).all()
