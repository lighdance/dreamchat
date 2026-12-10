"""Vercel 构建脚本：把 frontend/ 静态页面复制到 public/，并生成站点入口 index.html。

Vercel 会把 public/ 下的文件作为静态资源通过 CDN 提供；
frontend/ 仍是开发时的源码目录，避免直接移动影响本地工作流。
"""

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "frontend"
DST = ROOT / "public"


def main() -> None:
    if DST.exists():
        shutil.rmtree(DST)
    shutil.copytree(SRC, DST)
    # 根路径 "/" 默认进入首页 home.html
    shutil.copyfile(DST / "home.html", DST / "index.html")
    print(f"[build] copied {SRC} -> {DST}")


if __name__ == "__main__":
    main()
