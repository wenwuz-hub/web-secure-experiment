from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


# ---------- Auth & User ----------
class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, description="登录用户名（3-50位）")
    password: str = Field(..., min_length=6, max_length=64, description="登录密码（6-64位）")
    nickname: str = Field("", max_length=80, description="用户昵称")
    email: str = Field("", max_length=120, description="电子邮箱")
    department: str = Field("默认团队", max_length=80, description="所属部门/小组")


class LoginRequest(BaseModel):
    username: str = Field(..., description="用户名")
    password: str = Field(..., description="密码")


class UserOut(BaseModel):
    id: int
    username: str
    nickname: str
    email: str
    department: str
    role: str
    bio: str
    created_at: datetime

    model_config = {"from_attributes": True}


class LoginResponse(BaseModel):
    message: str
    session_id: str
    protocol: str
    expires_at: datetime
    user: UserOut


class UpdateProfileRequest(BaseModel):
    nickname: Optional[str] = Field(None, max_length=80, description="用户昵称")
    email: Optional[str] = Field(None, max_length=120, description="电子邮箱")
    department: Optional[str] = Field(None, max_length=80, description="所属部门")
    bio: Optional[str] = Field(None, max_length=255, description="个人简介")


class ChangePasswordRequest(BaseModel):
    old_password: str = Field(..., description="当前旧密码")
    new_password: str = Field(..., min_length=6, max_length=64, description="新密码（至少6位）")


class SessionOut(BaseModel):
    id: int
    session_prefix: str
    ip_address: str
    user_agent: str
    protocol: str
    expires_at: datetime
    revoked: bool
    is_current: bool
    created_at: datetime


# ---------- Documents ----------
class DocumentCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200, description="文档标题")
    category: str = Field("未分类", max_length=60, description="文档分类")
    tags: str = Field("", max_length=200, description="标签（逗号分隔）")
    content: str = Field("", description="Markdown 正文内容")
    custom_attributes: dict[str, Any] = Field(
        default_factory=dict,
        description="自定义 HTML 导出元数据属性（键值对，如 data-version, data-department）",
    )
    is_public: bool = Field(True, description="是否团队可见")


class DocumentUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    category: Optional[str] = Field(None, max_length=60)
    tags: Optional[str] = Field(None, max_length=200)
    content: Optional[str] = None
    custom_attributes: Optional[dict[str, Any]] = None
    is_public: Optional[bool] = None


class DocumentOut(BaseModel):
    id: int
    owner_id: int
    owner_username: str
    owner_nickname: str
    title: str
    category: str
    tags: str
    content: str
    custom_attributes: dict[str, Any]
    original_filename: str
    is_public: bool
    created_at: datetime
    updated_at: datetime


# ---------- Operation Logs ----------
class OperationLogOut(BaseModel):
    id: int
    user_id: Optional[int]
    username: str
    action: str
    method: str
    uri: str
    protocol: str
    ip_address: str
    status_code: int
    detail: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------- Security Lab ----------
class DefenseModeRequest(BaseModel):
    enabled: bool = Field(..., description="是否开启应用层防御（白名单校验 + CSP响应头）")
