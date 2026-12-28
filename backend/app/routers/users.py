from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import User, UserSession
from app.schemas import ChangePasswordRequest, UpdateProfileRequest, UserOut
from app.security import (
    get_current_session,
    get_current_user,
    hash_password,
    record_log,
    require_admin,
    verify_password,
)

router = APIRouter(prefix="/api/users", tags=["用户管理与信息维护"])


@router.put("/me", response_model=UserOut, summary="维护当前用户个人信息")
def update_my_profile(
    payload: UpdateProfileRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.nickname is not None:
        user.nickname = payload.nickname.strip()
    if payload.email is not None:
        user.email = payload.email.strip()
    if payload.department is not None:
        user.department = payload.department.strip()
    if payload.bio is not None:
        user.bio = payload.bio.strip()
    db.commit()
    db.refresh(user)
    record_log(db, request, "UPDATE_PROFILE", f"更新个人信息: nickname={user.nickname}, dept={user.department}", user=user)
    return user


@router.put("/me/password", summary="修改当前用户密码")
def change_my_password(
    payload: ChangePasswordRequest,
    request: Request,
    pair: tuple[User, UserSession] = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    user, current_sess = pair
    if not verify_password(payload.old_password, user.password_hash):
        record_log(db, request, "CHANGE_PASSWORD_FAILED", "旧密码校验失败", user=user, status_code=400)
        raise HTTPException(status_code=400, detail="当前旧密码不正确")

    user.password_hash = hash_password(payload.new_password)
    # 修改密码后吊销其他历史会话，增强安全性
    (
        db.query(UserSession)
        .filter(UserSession.user_id == user.id, UserSession.id != current_sess.id)
        .update({"revoked": True})
    )
    db.commit()
    record_log(db, request, "CHANGE_PASSWORD", "修改密码成功并吊销其余历史会话", user=user)
    return {"message": "密码修改成功"}


@router.delete("/me", summary="当前用户主动注销账号")
def delete_my_account(
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.username == "admin":
        raise HTTPException(status_code=400, detail="内置管理员账号不允许自行注销")
    username = user.username
    record_log(db, request, "SELF_DELETE_USER", f"用户主动注销账号: {username}", user=user)
    db.delete(user)
    db.commit()
    response.delete_cookie(key=settings.cookie_name, path="/")
    return {"message": f"账号 {username} 已注销删除"}


@router.get("", response_model=list[UserOut], summary="查询用户列表")
def list_users(
    keyword: Optional[str] = Query(None, description="按用户名/昵称/部门搜索"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(User)
    if keyword:
        like = f"%{keyword.strip()}%"
        query = query.filter(
            (User.username.like(like))
            | (User.nickname.like(like))
            | (User.department.like(like))
        )
    return query.order_by(User.id.asc()).all()


@router.delete("/{user_id}", summary="管理员删除指定用户")
def delete_user_by_admin(
    user_id: int,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if user_id == admin.id:
        raise HTTPException(status_code=400, detail="管理员不能删除自己的账号")
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="目标用户不存在")
    target_name = target.username
    db.delete(target)
    db.commit()
    record_log(db, request, "ADMIN_DELETE_USER", f"管理员删除用户: {target_name} (id={user_id})", user=admin)
    return {"message": f"已删除用户 {target_name}"}
