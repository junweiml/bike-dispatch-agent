"""按课程要求 a)–f 整理提交包：a 源码仓库 GitHub 地址、b 报告 PDF、c 汇报 PPT、d 演示视频、e 可执行文件、f 贡献量 Excel。"""

from __future__ import annotations

import argparse
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "提交"
TARGET = DIST / "黄俊伟（单人组）"
REPO_URL = "https://github.com/junweiml/bike-dispatch-agent"


def build_repo_note() -> None:
    """a 源码 Git 仓库：只放 GitHub 地址与克隆说明，源码不进压缩包以控制体积。"""
    (TARGET / "a_源码Git仓库_GitHub地址.md").write_text(
        "# a) 源码 Git 仓库\n\n"
        f"仓库地址：<{REPO_URL}>\n\n"
        "- 分支：`main`（完整提交历史，含 README 一键运行命令）\n"
        "- 克隆：`git clone https://github.com/junweiml/bike-dispatch-agent.git`\n"
        "- 一键运行：在仓库根目录执行 `docker compose up --build -d`，浏览器打开 <http://127.0.0.1:8000/>\n"
        "- 接口文档：<http://127.0.0.1:8000/docs>（10 个 REST 接口）\n"
        "- 测试：`python -m pytest tests -q --cov=app`（20 条用例，行覆盖率 89%）\n\n"
        "说明：源码仓库体积较大（含真实数据与演示视频），提交包内只给出地址，评审时克隆或在线浏览即可；"
        "`e_可执行文件_Docker/一键启动.bat` 也会在本地缺少源码时自动克隆该仓库。\n",
        encoding="utf-8",
        newline="\r\n",
    )


def build_runnable() -> None:
    """e_可执行文件_Docker：一键启动/停止脚本 + Docker 配置 + 启动说明。"""
    runnable = TARGET / "e_可执行文件_Docker"
    runnable.mkdir(parents=True)
    for name in ("Dockerfile", "docker-compose.yml", ".dockerignore"):
        shutil.copy2(ROOT / name, runnable / name)

    (runnable / "一键启动.bat").write_text(
        "@echo off\n"
        "chcp 65001 >nul\n"
        "cd /d \"%~dp0\"\n"
        "if not exist \"bike-dispatch-agent\\.git\" (\n"
        "  echo 正在从 GitHub 克隆源码仓库...\n"
        "  git clone " + REPO_URL + ".git\n"
        "  if errorlevel 1 (\n"
        "    echo 克隆失败：请确认已安装 Git 且能访问 GitHub。\n"
        "    pause\n"
        "    exit /b 1\n"
        "  )\n"
        ")\n"
        "cd /d \"bike-dispatch-agent\"\n"
        "docker compose up --build -d\n"
        "if errorlevel 1 (\n"
        "  echo 启动失败：请确认已安装并启动 Docker Desktop。\n"
        "  pause\n"
        "  exit /b 1\n"
        ")\n"
        "start \"\" http://127.0.0.1:8000/\n"
        "echo 已启动，控制台 http://127.0.0.1:8000/ ，接口文档 http://127.0.0.1:8000/docs\n"
        "pause\n",
        encoding="utf-8",
        newline="\r\n",
    )
    (runnable / "停止.bat").write_text(
        "@echo off\n"
        "chcp 65001 >nul\n"
        "cd /d \"%~dp0\"\n"
        "if not exist \"bike-dispatch-agent\" exit /b 0\n"
        "cd /d \"bike-dispatch-agent\"\n"
        "docker compose down\n"
        "pause\n",
        encoding="utf-8",
        newline="\r\n",
    )
    (runnable / "启动说明.md").write_text(
        "# 可执行文件（Docker Compose）\n\n"
        "源码仓库在 GitHub：" + REPO_URL + "（提交包内只放地址，减小体积）。\n\n"
        "## 前置条件\n\n"
        "- 已安装 Git 与 Docker Desktop（Windows / macOS）；Linux 用 Docker Engine + Compose 插件。\n\n"
        "## 启动\n\n"
        "1. 双击 `一键启动.bat`：脚本会在本目录检查/克隆 `bike-dispatch-agent` 仓库，然后执行 `docker compose up --build -d` 并打开浏览器。\n"
        "2. 或手动执行：\n\n"
        "```powershell\n"
        "git clone " + REPO_URL + ".git\n"
        "cd bike-dispatch-agent\n"
        "docker compose up --build -d\n"
        "```\n\n"
        "3. 浏览器打开 <http://127.0.0.1:8000/> 进入调度控制台，<http://127.0.0.1:8000/docs> 查看 10 个接口的 Swagger 文档。\n"
        "4. 首次启动会自动建库并落库 102,242 条真实订单（约 0.8 秒），健康检查 `GET /api/health` 返回 ok。\n\n"
        "## 停止\n\n"
        "双击 `停止.bat`，或执行 `docker compose down`。\n\n"
        "## 常见问题\n\n"
        "- 端口 8000 被占用：修改 `docker-compose.yml` 中的 `ports` 映射，例如 `\"8010:8000\"`，再重新启动。\n"
        "- 国内网络构建慢：先设置环境变量 `PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple` 再启动。\n",
        encoding="utf-8",
        newline="\r\n",
    )


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="整理课程提交包")
    ap.add_argument("--report", help="报告 PDF 路径（默认 output/报告 下成品）")
    ap.add_argument("--ppt", help="汇报 PPT 路径（默认 output/报告 下成品）")
    ap.add_argument("--video", help="演示视频路径（默认 output/答辩 下成品）")
    ap.add_argument("--xlsx", help="团队贡献量 Excel 路径（默认仓库根目录）")
    ap.add_argument("--copy-to", help="额外把 zip 复制到的目录，例如桌面")
    args = ap.parse_args(argv)

    if TARGET.exists():
        shutil.rmtree(TARGET)
    TARGET.mkdir(parents=True)

    report = ROOT / "output" / "报告"
    report_pdf = Path(args.report) if args.report else report / "软件工程大作业报告-共享单车智能调度.pdf"
    ppt = Path(args.ppt) if args.ppt else report / "软件工程大作业-共享单车智能调度.pptx"
    video = Path(args.video) if args.video else ROOT / "output" / "答辩" / "演示视频-共享单车智能调度（27秒）.mp4"
    xlsx = Path(args.xlsx) if args.xlsx else ROOT / "团队贡献量百分比表.xlsx"

    shutil.copy2(report_pdf, TARGET / "b_实验报告_共享单车智能调度.pdf")
    shutil.copy2(ppt, TARGET / "c_团队汇报PPT_共享单车智能调度.pptx")
    shutil.copy2(video, TARGET / "d_演示视频_共享单车智能调度.mp4")
    shutil.copy2(xlsx, TARGET / "f_团队贡献量百分比表.xlsx")

    build_repo_note()
    build_runnable()

    zip_path = DIST / "黄俊伟（单人组）.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for path in sorted(TARGET.rglob("*")):
            if path.is_file():
                zf.write(path, path.relative_to(DIST))
    size_mb = zip_path.stat().st_size / 1024 / 1024
    print(f"folder: {TARGET}")
    for item in sorted(TARGET.iterdir()):
        print("  " + item.name)
    print(f"zip: {zip_path} ({size_mb:.1f} MB)")
    total = sum(p.stat().st_size for p in TARGET.rglob("*") if p.is_file()) / 1024 / 1024
    print(f"folder size: {total:.1f} MB")
    if args.copy_to:
        dest = Path(args.copy_to) / zip_path.name
        shutil.copy2(zip_path, dest)
        print(f"copied to: {dest}")


if __name__ == "__main__":
    main()
