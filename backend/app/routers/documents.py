from pathlib import Path
from typing import Optional
from urllib.parse import quote

import jinja2
import markdown as md_lib
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import HTMLResponse, Response
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Document, User
from app.schemas import DocumentCreate, DocumentOut, DocumentUpdate
from app.security import (
    DANGEROUS_KEY_CHARS_RE,
    SAFE_ATTR_KEY_RE,
    get_current_user,
    record_log,
    validate_custom_attributes,
)

router = APIRouter(prefix="/api/documents", tags=["文档在线管理核心业务"])

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
jinja_env = jinja2.Environment(
    loader=jinja2.FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=jinja2.select_autoescape(["html", "xml"]),
)


def _to_doc_out(doc: Document) -> DocumentOut:
    return DocumentOut(
        id=doc.id,
        owner_id=doc.owner_id,
        owner_username=doc.owner.username if doc.owner else "unknown",
        owner_nickname=doc.owner.nickname if doc.owner else "未知用户",
        title=doc.title,
        category=doc.category,
        tags=doc.tags,
        content=doc.content,
        custom_attributes=doc.custom_attributes or {},
        original_filename=doc.original_filename,
        is_public=doc.is_public,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


def _check_view_permission(doc: Document, user: User) -> None:
    if not doc.is_public and doc.owner_id != user.id and user.role != "admin":
        raise HTTPException(status_code=403, detail="无权查看该私有文档")


def _check_edit_permission(doc: Document, user: User) -> None:
    if doc.owner_id != user.id and user.role != "admin":
        raise HTTPException(status_code=403, detail="仅文档作者或管理员可修改/删除该文档")


@router.get("", response_model=list[DocumentOut], summary="查询/搜索文档列表")
def list_documents(
    keyword: Optional[str] = Query(None, description="按标题、标签或正文搜索"),
    category: Optional[str] = Query(None, description="按文档分类筛选"),
    only_mine: bool = Query(False, description="是否仅查看自己创建的文档"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Document)
    if only_mine:
        query = query.filter(Document.owner_id == user.id)
    elif user.role != "admin":
        query = query.filter((Document.is_public.is_(True)) | (Document.owner_id == user.id))

    if category:
        query = query.filter(Document.category == category.strip())
    if keyword:
        like = f"%{keyword.strip()}%"
        query = query.filter(
            (Document.title.like(like))
            | (Document.tags.like(like))
            | (Document.content.like(like))
        )
    docs = query.order_by(Document.updated_at.desc(), Document.id.desc()).all()
    return [_to_doc_out(d) for d in docs]


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED, summary="新建在线文档")
def create_document(
    payload: DocumentCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    attrs = validate_custom_attributes(payload.custom_attributes)
    doc = Document(
        owner_id=user.id,
        title=payload.title.strip(),
        category=payload.category.strip() or "未分类",
        tags=payload.tags.strip(),
        content=payload.content,
        custom_attributes=attrs,
        original_filename="",
        is_public=payload.is_public,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    record_log(db, request, "CREATE_DOC", f"新建文档《{doc.title}》(id={doc.id})", user=user, status_code=201)
    return _to_doc_out(doc)


@router.post("/upload", response_model=DocumentOut, status_code=status.HTTP_201_CREATED, summary="上传本地 Markdown/文本文件")
async def upload_document(
    request: Request,
    file: UploadFile = File(..., description="上传 .md 或 .txt 文件"),
    category: str = Form("上传文档", description="文档分类"),
    tags: str = Form("", description="文档标签"),
    is_public: bool = Form(True, description="是否团队可见"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    filename = Path(file.filename or "untitled.md").name
    ext = Path(filename).suffix.lower()
    if ext not in (".md", ".markdown", ".txt"):
        raise HTTPException(status_code=400, detail="仅支持上传 .md / .markdown / .txt 文本文件")

    raw = await file.read()
    if len(raw) > 2 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="上传文件大小不能超过 2MB")

    try:
        content = raw.decode("utf-8")
    except UnicodeDecodeError:
        content = raw.decode("gbk", errors="replace")

    title = Path(filename).stem
    doc = Document(
        owner_id=user.id,
        title=title,
        category=category.strip() or "上传文档",
        tags=tags.strip(),
        content=content,
        custom_attributes={"data-source": "upload", "data-filename": filename},
        original_filename=filename,
        is_public=is_public,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    record_log(db, request, "UPLOAD_DOC", f"上传文档《{doc.title}》({filename}, id={doc.id})", user=user, status_code=201)
    return _to_doc_out(doc)


@router.get("/{doc_id}", response_model=DocumentOut, summary="获取单篇文档详情")
def get_document(
    doc_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    _check_view_permission(doc, user)
    return _to_doc_out(doc)


@router.put("/{doc_id}", response_model=DocumentOut, summary="更新文档内容与元数据属性")
def update_document(
    doc_id: int,
    payload: DocumentUpdate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    _check_edit_permission(doc, user)

    if payload.title is not None:
        doc.title = payload.title.strip()
    if payload.category is not None:
        doc.category = payload.category.strip() or "未分类"
    if payload.tags is not None:
        doc.tags = payload.tags.strip()
    if payload.content is not None:
        doc.content = payload.content
    if payload.custom_attributes is not None:
        doc.custom_attributes = validate_custom_attributes(payload.custom_attributes)
    if payload.is_public is not None:
        doc.is_public = payload.is_public

    db.commit()
    db.refresh(doc)
    record_log(db, request, "UPDATE_DOC", f"更新文档《{doc.title}》(id={doc.id})", user=user)
    return _to_doc_out(doc)


@router.delete("/{doc_id}", summary="删除文档")
def delete_document(
    doc_id: int,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    _check_edit_permission(doc, user)
    title = doc.title
    db.delete(doc)
    db.commit()
    record_log(db, request, "DELETE_DOC", f"删除文档《{title}》(id={doc_id})", user=user)
    return {"message": f"文档《{title}》已删除"}


@router.get("/{doc_id}/download", summary="下载文档为 Markdown 文件")
def download_document(
    doc_id: int,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    _check_view_permission(doc, user)
    record_log(db, request, "DOWNLOAD_DOC", f"下载文档《{doc.title}》(id={doc.id})", user=user)
    safe_name = quote(f"{doc.title}.md")
    return Response(
        content=doc.content.encode("utf-8"),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{safe_name}"},
    )


@router.get("/{doc_id}/export-html", response_class=HTMLResponse, summary="导出/预览独立 HTML 文档（CVE-2024-22195 演示接口）")
def export_document_html(
    doc_id: int,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    _check_view_permission(doc, user)

    raw_attrs = doc.custom_attributes or {}
    if settings.security_defense_enabled:
        # 纵深防御：即使数据库中存在历史恶意属性，在渲染前也强制过滤非法键名
        render_attrs = {
            str(k): str(v)
            for k, v in raw_attrs.items()
            if SAFE_ATTR_KEY_RE.match(str(k))
            and not DANGEROUS_KEY_CHARS_RE.search(str(k))
            and not str(k).lower().startswith("on")
        }
    else:
        render_attrs = {str(k): str(v) for k, v in raw_attrs.items()}

    body_html = md_lib.markdown(
        doc.content or "",
        extensions=["fenced_code", "tables", "nl2br"],
    )

    template = jinja_env.get_template("document_export.html")
    try:
        rendered = template.render(
            doc=doc,
            owner_name=doc.owner.nickname if doc.owner else "未知用户",
            body_html=body_html,
            custom_attrs=render_attrs,
            jinja2_version=jinja2.__version__,
            defense_enabled=settings.security_defense_enabled,
        )
    except ValueError as exc:
        # 当 Jinja2 升级至 >= 3.1.4 时，底层 xmlattr 过滤器会主动抛出 ValueError 阻断非法属性名
        record_log(
            db,
            request,
            "EXPORT_HTML_BLOCKED",
            f"Jinja2 {jinja2.__version__} 底层阻断非法 xmlattr 属性名: {exc}",
            user=user,
            status_code=400,
        )
        raise HTTPException(
            status_code=400,
            detail=f"Jinja2 {jinja2.__version__} 底层已阻断非法属性名注入（CVE-2024-22195 已修复）: {exc}",
        )

    record_log(db, request, "EXPORT_HTML", f"HTML 预览/导出文档《{doc.title}》(id={doc.id})", user=user)
    headers = {}
    if settings.security_defense_enabled:
        # 纵深防御安全响应头：禁用内联脚本与事件处理器执行
        headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'none'; style-src 'unsafe-inline'; "
            "img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        )
        headers["X-Content-Type-Options"] = "nosniff"
        headers["X-Frame-Options"] = "DENY"
    return HTMLResponse(content=rendered, headers=headers)
