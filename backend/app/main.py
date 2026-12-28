from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import Base, SessionLocal, engine, ensure_mysql_database_exists
from app.models import Document, User
from app.routers import auth, documents, logs, security, users
from app.security import get_protocol, hash_password


def seed_initial_data() -> None:
    """首次启动自动创建默认管理员账号与示例文档，便于开箱演示。"""
    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.username == "admin").first()
        if not admin:
            admin = User(
                username="admin",
                password_hash=hash_password("Admin123456"),
                nickname="系统管理员",
                email="admin@docplatform.local",
                department="安全研发组",
                role="admin",
                bio="文档在线管理系统默认管理员账号",
            )
            db.add(admin)
            db.commit()
            db.refresh(admin)

        if db.query(Document).count() == 0:
            demo_docs = [
                Document(
                    owner_id=admin.id,
                    title="欢迎使用云笺文档在线管理系统",
                    category="使用指南",
                    tags="入门,平台说明,HTTP/HTTPS",
                    content=(
                        "# 欢迎使用云笺文档在线管理系统\n\n"
                        "本平台为 **Web 安全实验作业** 搭建的文档在线管理系统，具备以下核心能力：\n\n"
                        "1. **用户与会话管理**：支持用户注册、登录/登出、个人资料维护、密码修改、账号删除及基于服务端数据库 + `HttpOnly Cookie` 的会话管理。\n"
                        "2. **操作记录审计**：自动记录登录、登出、资料修改、文档增删改及导出等关键操作。\n"
                        "3. **文档在线管理**：支持 Markdown 实时编辑与预览、关键词与分类检索、`.md/.txt` 文件上传与下载、自定义元数据 HTML 导出。\n"
                        "4. **双协议部署**：原生同时支持 `HTTP (8000)` 与 `HTTPS (8443)` 访问。\n"
                    ),
                    custom_attributes={
                        "data-version": "1.0",
                        "data-department": "security-lab",
                    },
                    is_public=True,
                ),
                Document(
                    owner_id=admin.id,
                    title="CVE-2024-22195 安全实验说明文档",
                    category="安全实验",
                    tags="CVE-2024-22195,Jinja2,XSS,攻防",
                    content=(
                        "# CVE-2024-22195 漏洞攻防实验说明\n\n"
                        "## 漏洞简介\n"
                        "- **CVE 编号**：`CVE-2024-22195`（关联修复：`CVE-2024-34064`）\n"
                        "- **受影响组件**：Python `Jinja2 < 3.1.3`（本实验初始安装 `Jinja2==3.1.2`）\n"
                        "- **漏洞成因**：Jinja2 模板引擎的 `xmlattr` 过滤器未禁止属性名（key）中包含空格，导致攻击者可通过可控的字典键名注入额外的 HTML 事件属性（如 `onclick` / `onfocus`），绕过 `autoescape=True` 触发跨站脚本攻击（XSS）。\n\n"
                        "## 防御策略\n"
                        "1. **组件升级（根治）**：将 `Jinja2` 升级至 `>= 3.1.4`（推荐 `3.1.5`）。\n"
                        "2. **输入白名单（纵深）**：限制自定义属性名仅匹配 `^data-[a-zA-Z0-9_-]{1,32}$`。\n"
                        "3. **响应头加固（纵深）**：在导出页面返回严格 `Content-Security-Policy` 与 `X-Content-Type-Options: nosniff`。\n"
                    ),
                    custom_attributes={
                        "data-cve": "CVE-2024-22195",
                        "data-component": "jinja2",
                    },
                    is_public=True,
                ),
            ]
            db.add_all(demo_docs)
            db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_mysql_database_exists()
    Base.metadata.create_all(bind=engine)
    seed_initial_data()
    yield


app = FastAPI(
    title="云笺文档在线管理系统 API",
    description=(
        "Web 安全实验平台后端接口文档：包含用户认证与会话管理、用户信息维护、"
        "操作审计日志、在线文档管理及 CVE-2024-22195 漏洞攻防演示接口。"
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(logs.router)
app.include_router(documents.router)
app.include_router(security.router)


@app.get("/api/health", tags=["系统状态"], summary="健康检查与当前访问协议检测")
def health_check(request: Request):
    return {
        "status": "ok",
        "protocol": get_protocol(request),
        "http_port": settings.http_port,
        "https_port": settings.https_port,
    }


# 挂载打包后的 Vue 3 前端静态资源，实现单端口同时提供前后端服务（HTTP/HTTPS 均适用）
if settings.frontend_dist.exists():
    assets_dir = settings.frontend_dist / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path in ("docs", "redoc", "openapi.json"):
            raise HTTPException(status_code=404, detail="Not Found")
        target = settings.frontend_dist / full_path
        if full_path and target.is_file():
            return FileResponse(str(target))
        index_file = settings.frontend_dist / "index.html"
        if index_file.is_file():
            return FileResponse(str(index_file))
        raise HTTPException(status_code=404, detail="Frontend not built")
