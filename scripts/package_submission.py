"""按课程要求 a)–f 整理提交包：a 源码 Git 仓库、b 报告 PDF、c 汇报 PPT、d 演示视频、e 可执行文件、f 贡献量 Excel。"""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "提交"
TARGET = DIST / "黄俊伟（单人组）"
SOURCE = TARGET / "a_源码Git仓库"

IGNORE_DIRS = {".venv", "__pycache__", ".pytest_cache", "_tmp", "_backup", "video_check", "ppt"}
IGNORE_FILES = {".coverage", "ui_demo.db", "ui_demo2.db", "ui_shot.db", "bike_smoke.db", "docker_build.log", "docker_pull.log"}


def ignore(directory: str, names: list[str]) -> set[str]:
    skipped = set()
    for name in names:
        if name in IGNORE_DIRS or name in IGNORE_FILES:
            skipped.add(name)
        if name.endswith((".pyc", ".db", ".db-wal", ".db-shm")):
            skipped.add(name)
    return skipped


def build_source() -> None:
    """a_源码Git仓库：干净的仓库快照，保留 .git 提交历史与 README 一键命令。"""
    SOURCE.mkdir(parents=True)
    for name in (".git", ".gitignore", ".dockerignore", "README.md", "requirements.txt",
                 "pytest.ini", "Dockerfile", "docker-compose.yml", "团队贡献量百分比表.xlsx",
                 "app", "sql", "scripts", "tests", "docs", "data", "tools"):
        src = ROOT / name
        dst = SOURCE / name
        if src.is_dir():
            shutil.copytree(src, dst, ignore=ignore)
        elif src.exists():
            shutil.copy2(src, dst)
    # output 只保留可复现的评估证据与界面截图，不带数据库与工作稿
    out = SOURCE / "output"
    for rel in ("答辩", "real", "ui"):
        shutil.copytree(ROOT / "output" / rel, out / rel, ignore=ignore)
    for rel in ("planner_compare.csv", "hourly_profile.csv", "hourly_detail.csv", "window_diagnosis.png"):
        if (ROOT / "output" / rel).exists():
            shutil.copy2(ROOT / "output" / rel, out / rel)


def build_runnable() -> None:
    """e_可执行文件_Docker：一键启动/停止脚本 + Docker 配置 + 启动说明。"""
    runnable = TARGET / "e_可执行文件_Docker"
    runnable.mkdir(parents=True)
    for name in ("Dockerfile", "docker-compose.yml", ".dockerignore"):
        shutil.copy2(ROOT / name, runnable / name)

    (runnable / "一键启动.bat").write_text(
        "@echo off\n"
        "chcp 65001 >nul\n"
        "cd /d \"%~dp0..\"\n"
        "for /d %%d in (a_*) do cd /d \"%%d\"\n"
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
        "cd /d \"%~dp0..\"\n"
        "for /d %%d in (a_*) do cd /d \"%%d\"\n"
        "docker compose down\n"
        "pause\n",
        encoding="utf-8",
        newline="\r\n",
    )
    (runnable / "启动说明.md").write_text(
        "# 可执行文件（Docker Compose）\n\n"
        "本目录提供一键启动脚本，构建上下文为上一级的 `a_源码Git仓库/`（内含 app、data、Dockerfile 与 docker-compose.yml）。\n\n"
        "## 前置条件\n\n"
        "- 已安装 Docker Desktop（Windows / macOS）或 Docker Engine + Compose 插件（Linux）。\n\n"
        "## 启动\n\n"
        "1. 双击 `一键启动.bat`（Windows）；或手动执行：\n\n"
        "```powershell\n"
        "cd ..\\a_源码Git仓库\n"
        "docker compose up --build -d\n"
        "```\n\n"
        "2. 浏览器打开 <http://127.0.0.1:8000/> 进入调度控制台，<http://127.0.0.1:8000/docs> 查看 10 个接口的 Swagger 文档。\n"
        "3. 首次启动会自动建库并落库 102,242 条真实订单（约 0.8 秒），健康检查 `GET /api/health` 返回 ok。\n\n"
        "## 停止\n\n"
        "双击 `停止.bat`，或执行 `docker compose down`。\n\n"
        "## 常见问题\n\n"
        "- 端口 8000 被占用：修改 `docker-compose.yml` 中的 `ports` 映射，例如 `\"8010:8000\"`，再重新启动。\n"
        "- 国内网络构建慢：先设置环境变量 `PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple` 再启动。\n",
        encoding="utf-8",
    )


def main() -> None:
    if TARGET.exists():
        shutil.rmtree(TARGET)
    TARGET.mkdir(parents=True)

    report = ROOT / "output" / "报告"
    shutil.copy2(report / "软件工程大作业报告-共享单车智能调度.pdf", TARGET / "b_实验报告_共享单车智能调度.pdf")
    shutil.copy2(report / "软件工程大作业-共享单车智能调度.pptx", TARGET / "c_团队汇报PPT_共享单车智能调度.pptx")
    shutil.copy2(ROOT / "output" / "答辩" / "演示视频-共享单车智能调度（27秒）.mp4", TARGET / "d_演示视频_共享单车智能调度（27秒）.mp4")
    shutil.copy2(ROOT / "团队贡献量百分比表.xlsx", TARGET / "f_团队贡献量百分比表.xlsx")

    build_source()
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


if __name__ == "__main__":
    main()
