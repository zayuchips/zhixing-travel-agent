# -*- coding: utf-8 -*-
"""桌面启动入口：起本地服务并用默认浏览器打开工作台。

打包后双击 Zhixing.exe 即可；源码下 `python desktop.py` 同样可用。
已有实例在跑时只打开浏览器，不再起第二个服务。
"""
import json
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser

APP_NAME = "智行 · 出行规划智能体"


def _health(port):
    try:
        url = "http://127.0.0.1:%d/api/status" % port
        with urllib.request.urlopen(url, timeout=0.8) as resp:
            return json.loads(resp.read().decode("utf-8")).get("app") == APP_NAME
    except Exception:
        return False


def _port_free(port):
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def _pick_port():
    if os.environ.get("PORT"):
        return int(os.environ["PORT"])
    if _port_free(8000):
        return 8000
    for port in range(8001, 8031):
        if _port_free(port):
            return port
    raise SystemExit("没有可用端口（8000–8030 都被占用），请先关闭占用程序或手动设 PORT")


def _seed_demo():
    """首次运行给体验账号放两份示例行程与模板，避免点「试用演示」进来是空工作台。"""
    import config
    import db
    import server

    db._connect()  # noqa: SLF001 建表
    server._ensure_demo_user()  # noqa: SLF001
    user = db.verify_user("demo", config.DEMO_PASSWORD)
    if not user or db.list_trips(user["id"], limit=1):
        return
    seed_path = os.path.join(config.RES_DIR, "data", "demo_seed.json")
    try:
        with open(seed_path, "r", encoding="utf-8") as f:
            seed = json.load(f)
    except (OSError, ValueError):
        return
    for trip in seed.get("trips") or []:
        db.create_trip(user["id"], trip.get("title") or "", trip.get("plan") or {})
    for tpl in seed.get("templates") or []:
        try:
            db.save_template(user["id"], tpl.get("name") or "", tpl.get("kind") or "packing",
                             tpl.get("items") or [])
        except Exception:
            pass


def _open_later(port):
    url = "http://127.0.0.1:%d" % port
    for _ in range(150):
        if _health(port):
            break
        time.sleep(0.1)
    try:
        webbrowser.open(url)
    except Exception:
        print("浏览器没自动打开，请手动访问：%s" % url)


def main():
    if "--new" not in sys.argv and _health(8000):
        webbrowser.open("http://127.0.0.1:8000")
        return
    port = _pick_port()
    os.environ["PORT"] = str(port)
    os.environ["BIND"] = "127.0.0.1"

    import config
    import server

    _seed_demo()
    print("\n数据目录：%s" % config.DATA_DIR)
    threading.Thread(target=_open_later, args=(port,), daemon=True).start()
    server.main()


if __name__ == "__main__":
    main()
