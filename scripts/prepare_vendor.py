# -*- coding: utf-8 -*-
"""打包前准备内置的 Node 运行时与 flyai CLI 单文件 bundle，输出到 vendor/flyai/。"""
import json
import os
import shutil
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "vendor", "flyai")
NODE_NAME = "node.exe" if os.name == "nt" else "node"
BUNDLE_REL = os.path.join("node_modules", "@fly-ai", "flyai-cli", "dist", "flyai-bundle.cjs")


def _find_node():
    node = os.environ.get("ZX_NODE") or shutil.which("node")
    if not node or not os.path.isfile(node):
        raise SystemExit("找不到 node：装 Node 22+ 或设 ZX_NODE 指向可执行文件")
    return os.path.abspath(node)


def _find_bundle(node):
    here = os.path.dirname(node)
    cands = []
    if os.environ.get("ZX_FLYAI_BUNDLE"):
        cands.append(os.environ["ZX_FLYAI_BUNDLE"])
    cands.append(os.path.join(here, BUNDLE_REL))
    cands.append(os.path.join(os.path.dirname(os.path.dirname(here)), "lib", "node_modules",
                              "@fly-ai", "flyai-cli", "dist", "flyai-bundle.cjs"))
    npm = shutil.which("npm") or os.path.join(here, "npm.cmd")
    if os.path.isfile(npm):
        try:
            out = subprocess.run([npm, "root", "-g"], capture_output=True, text=True, timeout=20)
            root = (out.stdout or "").strip()
            if root:
                cands.append(os.path.join(root, "@fly-ai", "flyai-cli", "dist", "flyai-bundle.cjs"))
        except Exception:
            pass
    for c in cands:
        if c and os.path.isfile(c):
            return os.path.abspath(c)
    raise SystemExit("找不到 flyai CLI：先 npm i -g @fly-ai/flyai-cli（或用 ZX_FLYAI_BUNDLE 指定 bundle）")


def main():
    node = _find_node()
    bundle = _find_bundle(node)
    os.makedirs(OUT, exist_ok=True)
    shutil.copyfile(node, os.path.join(OUT, NODE_NAME))
    shutil.copyfile(bundle, os.path.join(OUT, "flyai-bundle.cjs"))

    version = ""
    pkg = os.path.join(os.path.dirname(os.path.dirname(bundle)), "package.json")
    if os.path.isfile(pkg):
        try:
            version = json.load(open(pkg, encoding="utf-8")).get("version", "")
        except (OSError, ValueError):
            pass
    notes = [
        "Bundled runtime for hotel.quote (FlyAI CLI)",
        "node: %s" % node,
        "flyai-bundle.cjs: %s (version %s, MIT)" % (bundle, version or "?"),
        "Upstream: Node.js (MIT) + @fly-ai/flyai-cli (MIT).",
    ]
    with open(os.path.join(OUT, "README.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(notes) + "\n")
    lic = os.path.join(os.path.dirname(node), "LICENSE")
    if os.path.isfile(lic):
        shutil.copyfile(lic, os.path.join(OUT, "LICENSE-node.txt"))
    print("node -> %s (%.1f MB)" % (os.path.join(OUT, NODE_NAME),
                                    os.path.getsize(os.path.join(OUT, NODE_NAME)) / 1048576))
    print("bundle -> %s (%d bytes, v%s)" % (os.path.join(OUT, "flyai-bundle.cjs"),
                                            os.path.getsize(os.path.join(OUT, "flyai-bundle.cjs")), version or "?"))


if __name__ == "__main__":
    main()
