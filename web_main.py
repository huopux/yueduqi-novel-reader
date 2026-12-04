"""Web 版入口。

本机使用：  python web_main.py          → http://127.0.0.1:8000
局域网使用：python web_main.py --lan    → 手机连同一 WiFi，浏览器打开打印出的地址
"""

import argparse
import socket

import uvicorn

from reader.web.server import create_app


def lan_ip():
    """取本机在局域网里的 IP（通过一次不真正发包的 UDP 连接判断出口网卡）。"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def main():
    parser = argparse.ArgumentParser(description="建伟小说阅读器 Web 版")
    parser.add_argument("--lan", action="store_true",
                        help="绑定 0.0.0.0，允许手机等局域网设备访问")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    host = "0.0.0.0" if args.lan else "127.0.0.1"
    if args.lan:
        print(f"局域网模式已开启，手机浏览器访问：http://{lan_ip()}:{args.port}")
        print("（若打不开，请在 Windows 防火墙中放行该端口）")
    else:
        print(f"本机模式：http://127.0.0.1:{args.port}")
    uvicorn.run(create_app(), host=host, port=args.port)


if __name__ == "__main__":
    main()
