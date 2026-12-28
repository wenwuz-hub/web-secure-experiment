# 云笺文档在线管理系统（Web 安全实验平台）

本项目为 Web 安全课程实验作业搭建的**文档在线管理系统**，完整实现了用户管理、服务端会话管理、操作审计日志、文档在线编辑/Markdown 预览/上传下载/HTML 导出、**HTTP & HTTPS 双协议部署**以及 **CVE-2024-22195（Jinja2 `xmlattr` XSS）漏洞复现与纵深防御**。

---

## 一、技术架构与选型

| 层次 | 选型 | 说明 |
| :--- | :--- | :--- |
| 前端框架 | Vue 3 + Vite + Element Plus + Pinia + Vue Router | 响应式管理界面、Markdown 实时编辑预览 |
| 后端框架 | Python 3.12 + FastAPI + Uvicorn | RESTful API、自动生成 `/docs` OpenAPI 文档 |
| Web 服务器 | Uvicorn 原生双协议并发监听 | 同时提供 `HTTP (8000)` 与 `HTTPS (8443)`，并托管前端静态资源 |
| 数据库 | MySQL 8.4 LTS | 持久化存储用户、会话、文档、操作审计日志 |
| 持久化框架 | SQLAlchemy 2.0 ORM + PyMySQL | 参数化查询与对象关系映射 |
| 会话管理 | 服务端数据库会话表 (`user_sessions`) + `HttpOnly` Cookie | 支持过期校验、登出即时吊销、改密自动踢出历史会话、动态 `Secure` 标记 |
| 安全实验目标 | **CVE-2024-22195** (`Jinja2==3.1.2` -> `3.1.5`) | 复现 `xmlattr` 属性名空格注入并实现 3 层纵深防御 |

---

## 二、快速启动步骤

### 1. 填写 MySQL 密码
打开 `backend/.env`，将 `DB_PASSWORD=CHANGE_ME` 修改为你初始化 MySQL 8.4 时设置的 `root` 密码。

*(程序首次启动时会自动创建 `doc_platform` 数据库与全部 4 张表，并初始化默认管理员账号与示例文档；也可手动在 MySQL 中执行 `sql/init.sql`。)*

### 2. 启动 HTTP + HTTPS 双协议服务
在 `doc_platform` 目录下运行：
```powershell
.\start.ps1
```
启动成功后，可通过本机或局域网浏览器访问：
- **HTTP 访问**：`http://localhost:8000` / `http://<你的局域网IP>:8000`
- **HTTPS 访问**：`https://localhost:8443` / `https://<你的局域网IP>:8443`（自签名证书首次访问点击“高级 -> 继续前往”即可）
- **在线接口文档（Swagger UI）**：`http://localhost:8000/docs` 或 `https://localhost:8443/docs`
- **默认管理员账号**：`admin` / `Admin123456`

*(如果局域网 IP 变化，可重新运行 `.\certs\generate_cert.ps1` 重新生成包含新 IP 的 HTTPS 证书。)*

---

## 三、核心 RESTful 接口设计清单（可直接用于实验报告）

| 模块 | 功能描述 | 方法 & URI | 入口参数 | 输出参数 |
| :--- | :--- | :--- | :--- | :--- |
| 认证会话 | 用户注册 | `POST /api/auth/register` | JSON: `username`, `password`, `nickname`, `email`, `department` | `201`: 用户信息 (`UserOut`) |
| 认证会话 | 用户登录 | `POST /api/auth/login` | JSON: `username`, `password` | `200`: `session_id`, `protocol`, `expires_at`, `user` + Set-Cookie (`doc_session_id`) |
| 认证会话 | 用户登出 | `POST /api/auth/logout` | Cookie `doc_session_id` | `200`: `{"message": "已安全登出"}` |
| 认证会话 | 当前用户与会话 | `GET /api/auth/me` | Cookie `doc_session_id` | `200`: `user`, `session` |
| 认证会话 | 会话历史列表 | `GET /api/auth/sessions` | Cookie `doc_session_id` | `200`: `SessionOut[]` |
| 用户管理 | 维护个人信息 | `PUT /api/users/me` | JSON: `nickname`, `email`, `department`, `bio` | `200`: 更新后的 `UserOut` |
| 用户管理 | 修改登录密码 | `PUT /api/users/me/password` | JSON: `old_password`, `new_password` | `200`: `{"message": "密码修改成功"}` |
| 用户管理 | 主动注销账号 | `DELETE /api/users/me` | Cookie `doc_session_id` | `200`: 注销结果 |
| 用户管理 | 查询用户列表 | `GET /api/users` | Query: `keyword` (可选) | `200`: `UserOut[]` |
| 用户管理 | 管理员删除用户 | `DELETE /api/users/{user_id}` | Path: `user_id`（需 admin 角色） | `200`: 删除结果 |
| 操作审计 | 查询操作日志 | `GET /api/logs` | Query: `action`, `keyword`, `limit` | `200`: `OperationLogOut[]` |
| 文档业务 | 文档查询/搜索 | `GET /api/documents` | Query: `keyword`, `category`, `only_mine` | `200`: `DocumentOut[]` |
| 文档业务 | 新建在线文档 | `POST /api/documents` | JSON: `title`, `category`, `tags`, `content`, `custom_attributes`, `is_public` | `201`: `DocumentOut` |
| 文档业务 | 上传本地文档 | `POST /api/documents/upload` | FormData: `file` (`.md/.txt`), `category`, `tags`, `is_public` | `201`: `DocumentOut` |
| 文档业务 | 获取文档详情 | `GET /api/documents/{doc_id}` | Path: `doc_id` | `200`: `DocumentOut` |
| 文档业务 | 更新文档内容 | `PUT /api/documents/{doc_id}` | Path: `doc_id`; JSON: 待更新字段 | `200`: `DocumentOut` |
| 文档业务 | 删除文档 | `DELETE /api/documents/{doc_id}` | Path: `doc_id` | `200`: 删除结果 |
| 文档业务 | 下载 Markdown | `GET /api/documents/{doc_id}/download` | Path: `doc_id` | `200`: `text/markdown` 附件流 |
| 文档/安全 | HTML 预览导出 | `GET /api/documents/{doc_id}/export-html` | Path: `doc_id` | `200`: Jinja2 渲染的独立 HTML 页（CVE-2024-22195 触发点） |
| 安全实验 | 查询防御状态 | `GET /api/security/status` | 无 | `200`: Jinja2 版本、防御开关、漏洞状态 |
| 安全实验 | 切换防御模式 | `POST /api/security/defense-mode` | JSON: `enabled` (`true`/`false`，需 admin) | `200`: 切换后安全状态 |

---

## 四、Web 安全攻防实验操作流程（CVE-2024-22195）

### 阶段 1：漏洞复现（初始状态：`Jinja2==3.1.2` + `SECURITY_DEFENSE_ENABLED=false`）
1. 启动服务后，可用命令行运行自动化对比验证脚本（同时支持 HTTP 与 HTTPS）：
   ```powershell
   .\backend\.venv\Scripts\python.exe .\security_lab\verify_cve_2024_22195.py --base-url http://127.0.0.1:8000 --keep-doc
   # 或通过 HTTPS 验证：
   .\backend\.venv\Scripts\python.exe .\security_lab\verify_cve_2024_22195.py --base-url https://127.0.0.1:8443
   ```
2. 也可以在浏览器登录后进入 **「安全攻防实验」** 页面，在“漏洞复现模式”下输入含空格的属性名创建测试文档并打开 HTML 导出页，按 `F12` 查看 `<article id="exported-document" ...>` 元素源码，即可直接观察到属性名被空格拆分为独立 HTML 属性。

### 阶段 2：漏洞防御与双层验证
1. **应用层纵深防御**：在页面切换为 **「纵深防御模式」**（或在 `backend/.env` 中设置 `SECURITY_DEFENSE_ENABLED=true`）：
   - 写入与渲染阶段强制执行 `^data-[a-zA-Z0-9_-]{1,32}$` 属性名白名单，拦截空格及事件属性名；
   - 导出页面附加严格 `Content-Security-Policy: script-src 'none'`、`X-Content-Type-Options: nosniff` 与 `X-Frame-Options: DENY` 响应头。
2. **依赖组件根治升级**：升级 `Jinja2` 至官方修复版本 `3.1.5`：
   ```powershell
   .\backend\.venv\Scripts\pip.exe install -r .\backend\requirements-patched.txt
   ```
   升级后重启服务，进入「安全攻防实验」面板可看到状态变为 **已修复版本 (`Jinja2 3.1.5`)**；即使关闭应用层开关，Jinja2 底层 `xmlattr` 也会主动抛出 `ValueError` 拦截非法属性名。

---

## 五、目录结构
```text
doc_platform/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI 主入口、静态前端托管与初始数据种子
│   │   ├── config.py            # 环境变量与双协议/防御配置
│   │   ├── database.py          # SQLAlchemy 引擎与 MySQL 自动建库
│   │   ├── models.py            # ORM 数据表模型
│   │   ├── schemas.py           # Pydantic 请求/响应模型
│   │   ├── security.py          # bcrypt 密码、服务端会话、审计日志、白名单防御
│   │   ├── routers/             # auth / users / documents / logs / security
│   │   └── templates/           # document_export.html (Jinja2 xmlattr 模板)
│   ├── tests/test_platform.py   # 自动化端到端测试
│   ├── run_server.py            # HTTP + HTTPS 双协议并发启动器
│   ├── requirements.txt         # 含 Jinja2==3.1.2（复现阶段）
│   └── requirements-patched.txt # Jinja2==3.1.5（修复阶段）
├── frontend/                    # Vue 3 + Vite + Element Plus 前端源码与 dist 构建产物
├── certs/                       # OpenSSL 自签名证书生成脚本与本地证书
├── sql/init.sql                 # MySQL 8.4 完整建表 SQL
├── security_lab/                # CVE-2024-22195 攻防对比验证脚本
└── start.ps1                    # Windows 一键启动脚本
```
