import asyncio
import socket
import uvicorn

from app.config import settings


def get_lan_ip() -> str:
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        sock.close()
        return ip
    except OSError:
        return "127.0.0.1"


async def main() -> None:
    lan_ip = get_lan_ip()
    has_certs = settings.cert_file.exists() and settings.key_file.exists()

    print("=" * 68)
    print("  云笺文档在线管理系统 — HTTP & HTTPS 双协议服务启动")
    print("=" * 68)
    print(f"  [HTTP ] 本机访问  : http://localhost:{settings.http_port}")
    print(f"  [HTTP ] 局域网访问: http://{lan_ip}:{settings.http_port}")
    print(f"  [HTTP ] API 文档  : http://localhost:{settings.http_port}/docs")
    if has_certs:
        print(f"  [HTTPS] 本机访问  : https://localhost:{settings.https_port}")
        print(f"  [HTTPS] 局域网访问: https://{lan_ip}:{settings.https_port}")
        print(f"  [HTTPS] API 文档  : https://localhost:{settings.https_port}/docs")
    else:
        print("  [WARN ] 未检测到 certs/server.crt 或 server.key，仅启动 HTTP 服务！")
    print("  默认管理员账号    : admin / Admin123456")
    print("=" * 68)

    http_config = uvicorn.Config(
        "app.main:app",
        host=settings.app_host,
        port=settings.http_port,
        log_level="info",
    )
    servers = [uvicorn.Server(http_config).serve()]

    if has_certs:
        https_config = uvicorn.Config(
            "app.main:app",
            host=settings.app_host,
            port=settings.https_port,
            ssl_certfile=str(settings.cert_file),
            ssl_keyfile=str(settings.key_file),
            log_level="info",
        )
        servers.append(uvicorn.Server(https_config).serve())

    await asyncio.gather(*servers)


if __name__ == "__main__":
    asyncio.run(main())
