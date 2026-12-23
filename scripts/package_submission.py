"""整理提交包：把交付物与干净的源码副本放进“黄俊伟（单人组）”文件夹并压缩为 zip。"""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "提交"
TARGET = DIST / "黄俊伟（单人组）"
SOURCE = TARGET / "05_源码与数据"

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


def main() -> None:
    if TARGET.exists():
        shutil.rmtree(TARGET)
    TARGET.mkdir(parents=True)

    report = ROOT / "output" / "报告"
    shutil.copy2(report / "软件工程大作业报告-共享单车智能调度.pdf", TARGET / "01_课程报告_共享单车智能调度.pdf")
    shutil.copy2(report / "软件工程大作业-共享单车智能调度.pptx", TARGET / "02_答辩PPT_共享单车智能调度.pptx")
    shutil.copy2(ROOT / "output" / "答辩" / "演示视频-共享单车智能调度（27秒）.mp4", TARGET / "03_演示视频_共享单车智能调度（27秒）.mp4")
    shutil.copy2(ROOT / "团队贡献量百分比表.xlsx", TARGET / "04_团队贡献量百分比表.xlsx")

    # 干净的源码副本（保留 .git 提交历史）
    SOURCE.mkdir(parents=True)
    for name in (".git", ".gitignore", ".dockerignore", "README.md", "requirements.txt",
                 "pytest.ini", "Dockerfile", "docker-compose.yml", "app", "sql", "scripts", "tests",
                 "docs", "data", "tools"):
        src = ROOT / name
        dst = SOURCE / name
        if src.is_dir():
            shutil.copytree(src, dst, ignore=ignore)
        elif src.exists():
            shutil.copy2(src, dst)
    # output 只保留交付物与证据，不带工作稿
    out = SOURCE / "output"
    for rel in ("报告", "答辩", "real", "ui"):
        shutil.copytree(ROOT / "output" / rel, out / rel, ignore=ignore)
    for rel in ("planner_compare.csv", "hourly_profile.csv", "hourly_detail.csv", "window_diagnosis.png"):
        if (ROOT / "output" / rel).exists():
            shutil.copy2(ROOT / "output" / rel, out / rel)

    (TARGET / "00_交付说明.md").write_text("""# 交付说明

- 课程：2026-2027 学年第一学期《软件工程》课程设计（主讲教师：周小林）
- 题目：基于智能体闭环的共享单车智能调度系统设计与实现
- 团队：单人组，黄俊伟（组长），学号 202400203131，数据科学与大数据技术 2024 级
- 仓库：https://github.com/junweiml/bike-dispatch-agent

## 交付清单

| 编号 | 文件 | 说明 |
| --- | --- | --- |
| 01 | 01_课程报告_共享单车智能调度.pdf | 29 页，16 章，含目录、三张 UML 图、用户故事、三层数据模型、接口设计、白盒黑盒测试与智能体专章 |
| 02 | 02_答辩PPT_共享单车智能调度.pptx | 12 页，含全生命周期页、新版控制台截图与 27 秒内嵌演示录屏，带逐页讲者备注 |
| 03 | 03_演示视频_共享单车智能调度（27秒）.mp4 | 27 秒操作录屏：载入快照 → 触发智能体调度 → 方案与四段运行记录 |
| 04 | 04_团队贡献量百分比表.xlsx | 单人组 100%，智能体模块单独列出 40% |
| 05 | 05_源码与数据/ | GitHub 公开仓库（https://github.com/junweiml/bike-dispatch-agent）与本地 Git 历史、应用源码、测试、数据、文档、评估产物与 Docker 配置 |

## 一键运行

```powershell
cd 05_源码与数据
docker compose up --build -d
# 打开 http://127.0.0.1:8000/ ；接口文档 http://127.0.0.1:8000/docs
```

本地运行：

```powershell
pip install -r requirements.txt
$env:PYTHONPATH = (Get-Location)
uvicorn app.api.main:app --port 8000
```

测试：`python -m pytest tests -q --cov=app`（20 条用例，行覆盖率 89%）。
""", encoding="utf-8")

    zip_path = DIST / "黄俊伟（单人组）.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for path in sorted(TARGET.rglob("*")):
            if path.is_file():
                zf.write(path, path.relative_to(DIST))
    size_mb = zip_path.stat().st_size / 1024 / 1024
    print(f"folder: {TARGET}")
    print(f"zip: {zip_path} ({size_mb:.1f} MB)")
    total = sum(p.stat().st_size for p in TARGET.rglob("*") if p.is_file()) / 1024 / 1024
    print(f"folder size: {total:.1f} MB")


if __name__ == "__main__":
    main()
