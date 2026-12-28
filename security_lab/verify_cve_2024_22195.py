"""
CVE-2024-22195 (Jinja2 < 3.1.3 xmlattr 属性名空格注入) 本地实验验证脚本

用途：
  针对本地搭建的 doc_platform 实验平台（支持 HTTP 与 HTTPS），自动化对比：
  1) 漏洞复现模式：验证 Jinja2 3.1.2 的 xmlattr 过滤器未禁止属性名含空格，
     导致单个字典键被拆分为多个独立的 HTML 属性并输出到导出页面源码中；
  2) 纵深防御模式：开启应用层白名单与安全响应头后，验证非法属性键被 HTTP 400 拦截，
     且已存文档的导出页面不再输出非法属性并携带严格 CSP 响应头。

示例：
  python security_lab/verify_cve_2024_22195.py --base-url http://127.0.0.1:8000
  python security_lab/verify_cve_2024_22195.py --base-url https://127.0.0.1:8443
"""

import argparse
import re
import sys
import httpx


def main() -> int:
    parser = argparse.ArgumentParser(description="CVE-2024-22195 本地攻防对比验证脚本")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="实验平台地址 (http/https)")
    parser.add_argument("--username", default="admin", help="管理员用户名")
    parser.add_argument("--password", default="Admin123456", help="管理员密码")
    parser.add_argument("--keep-doc", action="store_true", help="保留测试文档便于浏览器查看截图")
    args = parser.parse_args()

    # 包含空格的非法属性键：用于演示 Jinja2 < 3.1.3 xmlattr 过滤器属性拆分缺陷
    malicious_key = "data-orig injected-attr=cve-2024-22195-demo data-tail"

    print("=" * 72)
    print(f"目标平台: {args.base_url}")
    print("=" * 72)

    with httpx.Client(base_url=args.base_url, verify=False, timeout=10.0) as client:
        # 1. 登录获取会话 Cookie
        login_res = client.post(
            "/api/auth/login",
            json={"username": args.username, "password": args.password},
        )
        if login_res.status_code != 200:
            print(f"[ERROR] 登录失败 ({login_res.status_code}): {login_res.text}")
            return 1
        print(f"[OK] 管理员登录成功，协议={login_res.json()['protocol'].upper()}")

        # 2. 查看初始安全状态
        status_before = client.get("/api/security/status").json()
        print(
            f"[INFO] 当前 Jinja2={status_before['jinja2_version']}, "
            f"受影响={status_before['jinja2_vulnerable']}, "
            f"应用层防御={status_before['app_defense_enabled']}"
        )

        # 3. 阶段一：切换至漏洞复现模式并发送含空格属性键
        print("\n--- [阶段 1] 漏洞复现测试（app_defense_enabled=False）---")
        client.post("/api/security/defense-mode", json={"enabled": False})

        create_res = client.post(
            "/api/documents",
            json={
                "title": "CVE-2024-22195 复现验证文档",
                "category": "安全实验",
                "tags": "CVE-2024-22195,验证",
                "content": "# CVE-2024-22195 复现文档\n\n检查 `<article>` 标签属性源码。",
                "custom_attributes": {malicious_key: "demo"},
                "is_public": True,
            },
        )
        if create_res.status_code != 201:
            print(f"[FAIL] 复现阶段创建文档失败: {create_res.status_code} {create_res.text}")
            return 1
        doc_id = create_res.json()["id"]
        print(f"[OK] 已写入含空格属性键的文档 (id={doc_id})")

        export_vuln = client.get(f"/api/documents/{doc_id}/export-html")
        if export_vuln.status_code == 200:
            m = re.search(r"<article[^>]*>", export_vuln.text)
            tag_line = m.group(0) if m else "(未找到 article 标签)"
            print(f"[HTML 渲染标签] {tag_line}")
            if "injected-attr=cve-2024-22195-demo" in tag_line:
                print("[RESULT] 复现成功！Jinja2 xmlattr 未拦截空格，成功拆分注入独立 HTML 属性。")
            else:
                print("[INFO] 未在标签中观察到属性注入（可能已升级 Jinja2 >= 3.1.4）。")
            print(f"[CSP 响应头] {export_vuln.headers.get('content-security-policy', '<未设置>')}")
        else:
            print(f"[INFO] 导出接口返回 {export_vuln.status_code}: {export_vuln.text}")

        # 4. 阶段二：开启纵深防御并复测相同请求
        print("\n--- [阶段 2] 漏洞防御验证（app_defense_enabled=True）---")
        client.post("/api/security/defense-mode", json={"enabled": True})

        blocked_res = client.post(
            "/api/documents",
            json={
                "title": "CVE-2024-22195 防御复测文档",
                "category": "安全实验",
                "tags": "CVE-2024-22195,防御",
                "content": "# 防御复测",
                "custom_attributes": {malicious_key: "demo"},
                "is_public": True,
            },
        )
        print(f"[写入接口复测] HTTP {blocked_res.status_code} -> {blocked_res.json().get('detail')}")

        export_safe = client.get(f"/api/documents/{doc_id}/export-html")
        m_safe = re.search(r"<article[^>]*>", export_safe.text)
        safe_tag = m_safe.group(0) if m_safe else "(未找到 article 标签)"
        print(f"[历史文档安全导出标签] {safe_tag}")
        print(f"[CSP 响应头] {export_safe.headers.get('content-security-policy', '<未设置>')}")
        print(f"[X-Content-Type-Options] {export_safe.headers.get('x-content-type-options', '<未设置>')}")

        if (
            blocked_res.status_code == 400
            and "injected-attr=" not in safe_tag
            and "script-src 'none'" in export_safe.headers.get("content-security-policy", "")
        ):
            print("\n[SUCCESS] 防御验证全部通过：非法属性写入被拦截，历史导出已过滤，CSP 响应头已生效！")
        else:
            print("\n[WARN] 部分防御检查未达预期，请核查配置。")

        # 5. 清理测试文档（除非指定 --keep-doc）
        if not args.keep_doc:
            client.delete(f"/api/documents/{doc_id}")
            print(f"\n[CLEANUP] 已清理临时测试文档 id={doc_id}（如需在浏览器查看请加 --keep-doc）")

    return 0


if __name__ == "__main__":
    sys.exit(main())
