#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
运动系统面板 · 手机体验版启动脚本

用法：
    python start_server.py

然后在手机浏览器中访问屏幕上打印的地址即可。
电脑和手机需要连接在同一个 WiFi 下。
"""

import http.server
import socketserver
import os
import sys

PORT = 8080

# 切换到本脚本所在目录，确保能正确找到 HTML 文件
os.chdir(os.path.dirname(os.path.abspath(__file__)))

Handler = http.server.SimpleHTTPRequestHandler
Handler.extensions_map['.json'] = 'application/json'

# 禁用缓存，方便开发调试
Handler.extensions_map['.html'] = 'text/html; charset=utf-8'

print("=" * 56)
print("  运动系统面板 · 手机体验版")
print("=" * 56)
print()
print("  服务已启动！")
print()
print("  📱 手机访问地址（请确保手机连接同一 WiFi）：")
print()

# 打印所有可能的局域网地址
import socket
hostname = socket.gethostname()
try:
    local_ip = socket.gethostbyname(hostname)
    print(f"  http://{local_ip}:{PORT}")
except Exception:
    pass

# 尝试更可靠的方式获取局域网 IP
try:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.connect(("8.8.8.8", 80))
    local_ip = s.getsockname()[0]
    s.close()
    print(f"  http://{local_ip}:{PORT}")
except Exception:
    pass

print(f"  http://localhost:{PORT}  （本机访问）")
print()
print("  打开后点击「添加到主屏幕」即可像 APP 一样使用")
print("  按 Ctrl+C 停止服务")
print()

with socketserver.TCPServer(("0.0.0.0", PORT), Handler) as httpd:
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n\n服务已停止。")
        sys.exit(0)
