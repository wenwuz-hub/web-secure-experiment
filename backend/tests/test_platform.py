import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# 在导入 app 之前指向临时测试 SQLite 库，避免影响生产 MySQL 数据
TEST_DB = Path(__file__).resolve().parent / "test_temp.db"
if TEST_DB.exists():
    TEST_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["SECURITY_DEFENSE_ENABLED"] = "false"

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c
    if TEST_DB.exists():
        try:
            TEST_DB.unlink()
        except OSError:
            pass


def test_health_and_frontend_bundle(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    home = client.get("/")
    assert home.status_code == 200
    assert "云笺文档" in home.text


def test_user_lifecycle_and_session_management(client: TestClient):
    # 注册新用户
    reg = client.post(
        "/api/auth/register",
        json={
            "username": "alice",
            "password": "Password123",
            "nickname": "爱丽丝",
            "email": "alice@example.com",
            "department": "测试组",
        },
    )
    assert reg.status_code == 201
    alice_id = reg.json()["id"]

    # 登录并获取 HttpOnly Cookie 会话
    login = client.post("/api/auth/login", json={"username": "alice", "password": "Password123"})
    assert login.status_code == 200
    assert "doc_session_id" in client.cookies

    # 查询当前用户与会话列表
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["username"] == "alice"

    sessions = client.get("/api/auth/sessions")
    assert sessions.status_code == 200
    assert len(sessions.json()) >= 1

    # 修改个人信息
    upd = client.put("/api/users/me", json={"nickname": "Alice Updated", "bio": "安全测试员"})
    assert upd.status_code == 200
    assert upd.json()["nickname"] == "Alice Updated"

    # 修改密码
    pwd = client.put("/api/users/me/password", json={"old_password": "Password123", "new_password": "NewPassword456"})
    assert pwd.status_code == 200

    # 查询操作审计日志
    logs = client.get("/api/logs")
    assert logs.status_code == 200
    actions = {item["action"] for item in logs.json()}
    assert {"REGISTER", "LOGIN", "UPDATE_PROFILE", "CHANGE_PASSWORD"}.issubset(actions)

    # 登出后原会话必须失效
    out = client.post("/api/auth/logout")
    assert out.status_code == 200
    assert client.get("/api/auth/me").status_code == 401

    # 管理员登录并删除测试用户
    admin_login = client.post("/api/auth/login", json={"username": "admin", "password": "Admin123456"})
    assert admin_login.status_code == 200
    del_res = client.delete(f"/api/users/{alice_id}")
    assert del_res.status_code == 200


def test_documents_crud_upload_download_and_cve_lab(client: TestClient):
    # 确保管理员登录
    assert client.post("/api/auth/login", json={"username": "admin", "password": "Admin123456"}).status_code == 200

    # 1. 上传本地 Markdown 文件
    upload_res = client.post(
        "/api/documents/upload",
        files={"file": ("sample_note.md", b"# Upload Test\n\nHello Markdown!", "text/markdown")},
        data={"category": "上传文档", "tags": "上传,测试", "is_public": "true"},
    )
    assert upload_res.status_code == 201
    uploaded_id = upload_res.json()["id"]

    # 2. 下载 Markdown 文件
    dl = client.get(f"/api/documents/{uploaded_id}/download")
    assert dl.status_code == 200
    assert "Hello Markdown!" in dl.text

    # 3. CVE-2024-22195 漏洞复现模式测试
    client.post("/api/security/defense-mode", json={"enabled": False})
    injected_key = "data-orig injected-attr=cve-2024-22195-verified data-tail"
    vuln_doc = client.post(
        "/api/documents",
        json={
            "title": "CVE 复现测试",
            "category": "安全实验",
            "tags": "CVE",
            "content": "测试正文",
            "custom_attributes": {injected_key: "ok"},
            "is_public": True,
        },
    )
    assert vuln_doc.status_code == 201
    vuln_id = vuln_doc.json()["id"]

    html_vuln = client.get(f"/api/documents/{vuln_id}/export-html")
    assert html_vuln.status_code == 200
    assert "injected-attr=cve-2024-22195-verified" in html_vuln.text
    assert "content-security-policy" not in {k.lower() for k in html_vuln.headers.keys()}

    # 4. 开启防御模式并验证拦截 + 过滤 + CSP
    client.post("/api/security/defense-mode", json={"enabled": True})
    blocked = client.post(
        "/api/documents",
        json={
            "title": "应被拦截的文档",
            "category": "安全实验",
            "content": "测试",
            "custom_attributes": {injected_key: "ok"},
            "is_public": True,
        },
    )
    assert blocked.status_code == 400
    assert "安全防御已拦截" in blocked.json()["detail"]

    html_safe = client.get(f"/api/documents/{vuln_id}/export-html")
    assert html_safe.status_code == 200
    assert "injected-attr=cve-2024-22195-verified" not in html_safe.text
    assert "script-src 'none'" in html_safe.headers.get("content-security-policy", "")

    # 清理
    assert client.delete(f"/api/documents/{uploaded_id}").status_code == 200
    assert client.delete(f"/api/documents/{vuln_id}").status_code == 200
