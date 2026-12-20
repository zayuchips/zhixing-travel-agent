# -*- coding: utf-8 -*-
"""智行 · 出行规划智能体 —— 全局配置。

所有配置都可以用环境变量覆盖，默认值保证「零安装、零密钥」也能完整跑通。
"""
import os
import sys
import threading

# 打包成 exe 后：代码与静态资源在只读的解包目录（RES_DIR），
# 数据库 / .env / 上传 / 缓存必须落在可写目录（ROOT_DIR，即 exe 所在目录）。
FROZEN = bool(getattr(sys, "frozen", False))
if FROZEN:
    ROOT_DIR = os.path.dirname(os.path.abspath(sys.executable))
    RES_DIR = getattr(sys, "_MEIPASS", ROOT_DIR)
else:
    ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
    RES_DIR = ROOT_DIR

BASE_DIR = RES_DIR  # 兼容旧引用：只读资源根
DATA_DIR = os.environ.get("ZX_DATA_DIR") or os.path.join(ROOT_DIR, "data")
STATIC_DIR = os.path.join(RES_DIR, "static")
GUIDES_DIR = os.path.join(DATA_DIR, "guides")


def _data_file(name):
    """运行时数据优先（用户可改），没有则退回随包资源里的同名文件。"""
    local = os.path.join(DATA_DIR, name)
    if os.path.isfile(local):
        return local
    return os.path.join(RES_DIR, "data", name)


CITIES_FILE = _data_file("cities.json")


def _load_dotenv(path):
    """读项目根的 .env。已存在的环境变量优先（命令行 > .env），不覆盖。

    这样本地凭据放 .env 就能跑，不用每次 export；.env 已在 .gitignore 里。
    """
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, val = line.split("=", 1)
                key, val = key.strip(), val.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = val
    except OSError:
        pass


_load_dotenv(os.path.join(ROOT_DIR, ".env"))

PORT = int(os.environ.get("PORT", "8000"))
# 托管平台会注入 PORT 并要求监听 0.0.0.0；本机直接运行仍只绑回环地址。
BIND = os.environ.get("BIND") or ("0.0.0.0" if os.environ.get("PORT") else "127.0.0.1")
DB_PATH = os.environ.get("DB_PATH", os.path.join(DATA_DIR, "zhixing.db"))

APP_NAME = "智行 · 出行规划智能体"
APP_VERSION = "3.1.0"

# 飞猪（FlyAI）实时房价、高德 Key、模型 Key / 模型名由 refresh() 放进 _DEFAULTS：
# 每个登录用户可以在设置页填自己的 Key，只覆盖自己那一路请求（见 __getattr__）。

# 公开部署时用：关掉注册、改掉体验账号密码。默认保持本地演示的行为不变。
DISABLE_SIGNUP = os.environ.get("DISABLE_SIGNUP", "0") == "1"
DEMO_PASSWORD = os.environ.get("DEMO_PASSWORD", "demo1234")

# ---- 大模型接入（可选）------------------------------------------------
# provider: auto / demo / openai_compat
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "auto")
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com/v1")
LLM_TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "25"))

# ---- 高德 Web 服务 API（可选）----------------------------------------
# 申请时必须选「Web服务」平台，不是「Web端(JS API)」，两者 Key 不通用。
# 不填也能跑：poi / hotel 工具会回退本地示例数据并标注 source=local。
AMAP_PLACE_URL = "https://restapi.amap.com/v3/place/text"
AMAP_DETAIL_URL = "https://restapi.amap.com/v3/place/detail"
AMAP_GEO_URL = "https://restapi.amap.com/v3/geocode/geo"
AMAP_WALKING_URL = "https://restapi.amap.com/v3/direction/walking"
AMAP_DRIVING_URL = "https://restapi.amap.com/v3/direction/driving"
AMAP_TRANSIT_URL = "https://restapi.amap.com/v3/direction/transit/integrated"

# ---- Pi agent harness（本项目的主引擎）--------------------------------
# 需要 Node 22+ 与 npm i -g @earendil-works/pi-coding-agent
PI_BIN = os.environ.get("PI_BIN", "pi")
PI_PROVIDER = os.environ.get("PI_PROVIDER", "")
# 系统提示词文件；留空用项目根的 SYSTEM.md。参赛模式会指向 benchmark/SYSTEM.md
PI_SYSTEM_PROMPT = os.environ.get("PI_SYSTEM_PROMPT", "")
PI_TIMEOUT = float(os.environ.get("PI_TIMEOUT", "120"))
# 每个登录会话一个长驻子进程；超过这个数量就关掉最久没用的那个
PI_MAX_SESSIONS = int(os.environ.get("PI_MAX_SESSIONS", "6"))

# ---- 外部工具（无需密钥的公共服务）------------------------------------
GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
# 注意：用 http。macOS 自带 Python 3.9 链的是 LibreSSL，访问 OSRM 官方演示服的
# https 会报 SSLV3_ALERT_HANDSHAKE_FAILURE；http 端点返回同样的数据。
OSRM_URL = os.environ.get("OSRM_URL", "http://router.project-osrm.org/route/v1/driving")
HTTP_TIMEOUT = float(os.environ.get("HTTP_TIMEOUT", "12"))

# ---- 实际花费多币种：汇率来源（Frankfurter，免 Key）----------------------
FX_URL = os.environ.get("FX_URL", "https://api.frankfurter.app/latest")
FX_TIMEOUT = float(os.environ.get("FX_TIMEOUT", "4"))
FX_CACHE_TTL = int(os.environ.get("FX_CACHE_TTL", "43200"))

# 工具调用失败后是否允许用离线兜底数据（答辩机房断网也能演示）
ALLOW_OFFLINE_FALLBACK = os.environ.get("ALLOW_OFFLINE_FALLBACK", "1") == "1"

# ---------------- 设置页：读写 .env ----------------

EDITABLE = ("DASHSCOPE_API_KEY", "LLM_API_KEY", "AMAP_KEY", "LLM_MODEL", "PI_MODEL",
            "FLYAI_API_KEY")


def env_path():
    return os.path.join(ROOT_DIR, ".env")


def update_env(updates):
    """把键值写回 .env，保留注释与其他行，然后刷新进程内配置立即生效。"""
    valid = {k: v for k, v in updates.items() if k in EDITABLE}
    if not valid:
        return {}

    lines = []
    try:
        with open(env_path(), "r", encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        pass

    out, seen = [], set()
    for line in lines:
        s = line.strip()
        if s and not s.startswith("#") and "=" in s:
            key = s.split("=", 1)[0].strip()
            if key in valid:
                out.append("%s=%s" % (key, valid[key]))
                seen.add(key)
                continue
        out.append(line)
    for key, val in valid.items():
        if key not in seen:
            out.append("%s=%s" % (key, val))

    with open(env_path(), "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")

    for key, val in valid.items():
        os.environ[key] = val
    refresh()
    return valid


def refresh():
    """把环境变量重新读进默认配置。改完 .env 后调用。"""
    global LLM_BASE_URL
    LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com/v1")
    _DEFAULTS.update({
        "AMAP_KEY": os.environ.get("AMAP_KEY", ""),
        "LLM_API_KEY": os.environ.get("LLM_API_KEY", "") or os.environ.get("DASHSCOPE_API_KEY", ""),
        "LLM_MODEL": os.environ.get("LLM_MODEL", "deepseek-chat"),
        "PI_MODEL": os.environ.get("PI_MODEL", ""),
        "FLYAI_API_KEY": os.environ.get("FLYAI_API_KEY", ""),
    })


# ---------------- 用户级 Key 覆盖（只作用于当前请求线程） ----------------
_OVERRIDABLE = ("AMAP_KEY", "LLM_API_KEY", "LLM_MODEL", "PI_MODEL", "FLYAI_API_KEY")
_DEFAULTS = {}
_OVR = threading.local()


def __getattr__(name):
    """AMAP_KEY / LLM_API_KEY 等：线程里有登录用户自己的设置就用它，否则回退默认。"""
    if name in _OVERRIDABLE:
        vals = getattr(_OVR, "values", None)
        if vals and name in vals:
            return vals[name]
        return _DEFAULTS[name]
    raise AttributeError("module %r has no attribute %r" % (__name__, name))


def set_request_env(values):
    data = {k: str(v) for k, v in (values or {}).items() if k in _OVERRIDABLE and v}
    _OVR.values = data or None


def clear_request_env():
    _OVR.values = None


def request_env_snapshot():
    """当前线程里生效的用户级覆盖快照，供后台线程（标题 / 记忆抽取）继承。"""
    vals = getattr(_OVR, "values", None)
    return dict(vals) if vals else None


refresh()
