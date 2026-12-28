import re
import secrets
from datetime import datetime, timedelta
from typing import Any, Optional

import bcrypt
import jinja2
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import OperationLog, User, UserSession

# CVE-2024-22195 防御白名单：仅允许安全的数据属性名 data-[a-z0-9_-]
SAFE_ATTR_KEY_RE = re.compile(r"^data-[a-zA-Z0-9_-]{1,32}$")
DANGEROUS_KEY_CHARS_RE = re.compile(r"[\s/>=\"'`]")


def hash_password(plain_password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except ValueError:
        return False


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def get_protocol(request: Request) -> str:
    return request.headers.get("x-forwarded-proto", request.url.scheme)


def create_user_session(db: Session, user: User, request: Request) -> UserSession:
    token = secrets.token_urlsafe(32)
    expires_at = datetime.now() + timedelta(hours=settings.session_expire_hours)
    sess = UserSession(
        session_id=token,
        user_id=user.id,
        ip_address=get_client_ip(request),
        user_agent=(request.headers.get("user-agent") or "")[:250],
        protocol=get_protocol(request),
        expires_at=expires_at,
        revoked=False,
    )
    db.add(sess)
    db.commit()
    db.refresh(sess)
    return sess


def extract_session_token(request: Request) -> Optional[str]:
    cookie_token = request.cookies.get(settings.cookie_name)
    if cookie_token:
        return cookie_token
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    return None


def get_current_session(
    request: Request,
    db: Session = Depends(get_db),
) -> tuple[User, UserSession]:
    token = extract_session_token(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="未登录或会话凭证缺失，请先登录",
        )
    sess = (
        db.query(UserSession)
        .filter(UserSession.session_id == token, UserSession.revoked.is_(False))
        .first()
    )
    if not sess or sess.expires_at < datetime.now():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="会话已失效或过期，请重新登录",
        )
    user = db.query(User).filter(User.id == sess.user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="关联用户不存在",
        )
    return user, sess


def get_current_user(
    pair: tuple[User, UserSession] = Depends(get_current_session),
) -> User:
    return pair[0]


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="仅管理员可执行此操作",
        )
    return user


def record_log(
    db: Session,
    request: Request,
    action: str,
    detail: str = "",
    user: Optional[User] = None,
    status_code: int = 200,
) -> None:
    log = OperationLog(
        user_id=user.id if user else None,
        username=user.username if user else "anonymous",
        action=action,
        method=request.method,
        uri=str(request.url.path),
        protocol=get_protocol(request),
        ip_address=get_client_ip(request),
        status_code=status_code,
        detail=detail[:500],
    )
    db.add(log)
    db.commit()


def parse_jinja2_version() -> tuple[int, int, int]:
    parts = re.findall(r"\d+", jinja2.__version__)
    nums = [int(p) for p in parts[:3]]
    while len(nums) < 3:
        nums.append(0)
    return (nums[0], nums[1], nums[2])


def is_jinja2_vulnerable() -> bool:
    # CVE-2024-22195 affects Jinja2 < 3.1.3; CVE-2024-34064 affects Jinja2 < 3.1.4
    return parse_jinja2_version() < (3, 1, 4)


def validate_custom_attributes(attrs: Optional[dict[str, Any]]) -> dict[str, str]:
    """
    对文档自定义导出 HTML 元数据属性进行校验。
    - 当 SECURITY_DEFENSE_ENABLED=False（漏洞复现模式）：不拦截含空格的属性名，
      允许复现 Jinja2==3.1.2 的 CVE-2024-22195 xmlattr XSS 注入漏洞。
    - 当 SECURITY_DEFENSE_ENABLED=True（纵深防御模式）：强制执行 data-* 白名单正则，
      拦截空格、特殊符号及事件处理器属性（如 onclick/onfocus/onload）。
    """
    if not attrs:
        return {}
    cleaned: dict[str, str] = {}
    for raw_k, raw_v in attrs.items():
        key = str(raw_k)
        val = str(raw_v)
        if settings.security_defense_enabled:
            if (
                not SAFE_ATTR_KEY_RE.match(key)
                or DANGEROUS_KEY_CHARS_RE.search(key)
                or key.lower().startswith("on")
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"安全防御已拦截非法属性名 '{key}'："
                        "仅允许符合 ^data-[a-zA-Z0-9_-]{1,32}$ 的安全自定义属性名（CVE-2024-22195 防御策略）"
                    ),
                )
        cleaned[key] = val
    return cleaned


def get_security_status(request: Request) -> dict[str, Any]:
    jinja_vuln = is_jinja2_vulnerable()
    app_defense = settings.security_defense_enabled
    if not jinja_vuln and app_defense:
        level = "PROTECTED"
        summary = "已完成纵深防御：Jinja2 已升级至安全版本，且启用了属性白名单校验与严格 CSP 响应头。"
    elif not jinja_vuln or app_defense:
        level = "PARTIALLY_PROTECTED"
        summary = (
            "已启用应用层白名单与 CSP 防御（建议同时升级 Jinja2 至 >= 3.1.4 完成底层修复）。"
            if app_defense
            else "Jinja2 已升级至安全版本（建议同时开启应用层白名单与 CSP 实现纵深防御）。"
        )
    else:
        level = "VULNERABLE"
        summary = "当前处于【漏洞复现模式】：Jinja2 < 3.1.4 且未开启应用层属性名白名单，可复现 CVE-2024-22195。"

    return {
        "cve_id": "CVE-2024-22195",
        "related_cve": "CVE-2024-34064",
        "component": "Jinja2",
        "jinja2_version": jinja2.__version__,
        "jinja2_vulnerable": jinja_vuln,
        "app_defense_enabled": app_defense,
        "protection_level": level,
        "protocol": get_protocol(request),
        "summary": summary,
    }
