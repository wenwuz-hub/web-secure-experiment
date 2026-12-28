from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import User, UserSession
from app.schemas import LoginRequest, LoginResponse, RegisterRequest, SessionOut, UserOut
from app.security import (
    create_user_session,
    get_current_session,
    get_protocol,
    hash_password,
    record_log,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["用户认证与会话管理"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED, summary="用户注册")
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    exists = db.query(User).filter(User.username == payload.username.strip()).first()
    if exists:
        record_log(db, request, "REGISTER_FAILED", f"用户名 {payload.username} 已存在", status_code=400)
        raise HTTPException(status_code=400, detail="用户名已被注册")

    user = User(
        username=payload.username.strip(),
        password_hash=hash_password(payload.password),
        nickname=payload.nickname.strip() or payload.username.strip(),
        email=payload.email.strip(),
        department=payload.department.strip() or "默认团队",
        role="user",
        bio="",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    record_log(db, request, "REGISTER", f"新用户注册成功: {user.username}", user=user, status_code=201)
    return user


@router.post("/login", response_model=LoginResponse, summary="用户登录（签发服务端会话与 HttpOnly Cookie）")
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username.strip()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        record_log(db, request, "LOGIN_FAILED", f"尝试登录失败: {payload.username}", status_code=401)
        raise HTTPException(status_code=401, detail="用户名或密码错误")

    sess = create_user_session(db, user, request)
    proto = get_protocol(request)
    is_https = proto == "https"
    response.set_cookie(
        key=settings.cookie_name,
        value=sess.session_id,
        max_age=settings.session_expire_hours * 3600,
        httponly=True,
        samesite="lax",
        secure=is_https,
        path="/",
    )
    record_log(
        db,
        request,
        "LOGIN",
        f"用户通过 {proto.upper()} 登录成功，会话ID前缀={sess.session_id[:8]}",
        user=user,
        status_code=200,
    )
    return LoginResponse(
        message="登录成功",
        session_id=sess.session_id,
        protocol=proto,
        expires_at=sess.expires_at,
        user=UserOut.model_validate(user),
    )


@router.post("/logout", summary="用户登出（吊销服务端会话并清除 Cookie）")
def logout(
    request: Request,
    response: Response,
    pair: tuple[User, UserSession] = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    user, sess = pair
    sess.revoked = True
    db.commit()
    response.delete_cookie(key=settings.cookie_name, path="/")
    record_log(db, request, "LOGOUT", f"用户登出，已吊销会话 {sess.session_id[:8]}", user=user)
    return {"message": "已安全登出"}


@router.get("/me", summary="获取当前登录用户及会话信息")
def get_me(
    request: Request,
    pair: tuple[User, UserSession] = Depends(get_current_session),
):
    user, sess = pair
    return {
        "user": UserOut.model_validate(user),
        "session": {
            "session_prefix": sess.session_id[:10] + "...",
            "protocol": get_protocol(request),
            "login_protocol": sess.protocol,
            "ip_address": sess.ip_address,
            "expires_at": sess.expires_at,
            "created_at": sess.created_at,
        },
    }


@router.get("/sessions", response_model=list[SessionOut], summary="查看当前用户的会话列表")
def list_my_sessions(
    pair: tuple[User, UserSession] = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    user, current_sess = pair
    rows = (
        db.query(UserSession)
        .filter(UserSession.user_id == user.id)
        .order_by(UserSession.created_at.desc())
        .limit(20)
        .all()
    )
    return [
        SessionOut(
            id=r.id,
            session_prefix=r.session_id[:10] + "...",
            ip_address=r.ip_address,
            user_agent=r.user_agent,
            protocol=r.protocol,
            expires_at=r.expires_at,
            revoked=r.revoked,
            is_current=(r.id == current_sess.id),
            created_at=r.created_at,
        )
        for r in rows
    ]
