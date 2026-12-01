"""准备工具目录里的嵌入式 Python 3.11，并拷上运行器源码。

用法：python packaging/bundle_python.py --dest dist/graphcanvas
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from importlib.metadata import version
from pathlib import Path


EMBED_VERSION = "3.11.9"
EMBED_NAME = f"python-{EMBED_VERSION}-embed-amd64.zip"
EMBED_URL = f"https://www.python.org/ftp/python/{EMBED_VERSION}/{EMBED_NAME}"
_DROPPED = frozenset({"PYTHONHOME", "PYTHONPATH", "PYTHONEXECUTABLE", "_MEIPASS2"})


def render_pth(existing: str) -> str:
    kept: list[str] = []
    for line in existing.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped == "import site" or stripped.startswith("import site"):
            continue
        if stripped in {"../runner", "Lib\\site-packages", "Lib/site-packages"}:
            continue
        kept.append(stripped)
    if not any(item.startswith("python3") and item.endswith(".zip") for item in kept):
        kept.insert(0, "python311.zip")
    if "." not in kept:
        kept.append(".")
    kept.extend(["../runner", r"Lib\site-packages", "import site"])
    return "\n".join(kept) + "\n"


def _clean_env() -> dict[str, str]:
    env = dict(os.environ)
    for key in list(env):
        upper = key.upper()
        if upper in _DROPPED or upper.startswith("_PYI_"):
            del env[key]
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    return env


def _download(url: str, target: Path) -> None:
    if target.is_file() and target.stat().st_size > 0:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    print(f"下载 {url}")
    urllib.request.urlretrieve(url, target)


def _host_pip_install(target: Path, requirement: str) -> None:
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--upgrade",
            "--target",
            str(target),
            requirement,
        ],
        check=False,
    )
    if completed.returncode != 0:
        raise SystemExit(completed.returncode)


def copy_runner(repo: Path, dest: Path) -> None:
    package = dest / "runner" / "graphcanvas"
    package.mkdir(parents=True, exist_ok=True)
    for name in ("__init__.py", "runner.py"):
        shutil.copyfile(repo / "graphcanvas" / name, package / name)


def bundle(dest: Path, repo: Path, cache: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    python_dir = dest / "python"
    if python_dir.exists():
        shutil.rmtree(python_dir)
    python_dir.mkdir()
    archive = cache / EMBED_NAME
    _download(EMBED_URL, archive)
    with zipfile.ZipFile(archive) as packed:
        packed.extractall(python_dir)
    pth_files = list(python_dir.glob("python*._pth"))
    if len(pth_files) != 1:
        raise SystemExit(f"期望一份 ._pth，实际是 {pth_files}")
    pth = pth_files[0]
    pth.write_text(render_pth(pth.read_text(encoding="utf-8")), encoding="utf-8")
    python = python_dir / "python.exe"
    site_packages = python_dir / "Lib" / "site-packages"
    site_packages.mkdir(parents=True, exist_ok=True)
    print("安装 pip")
    _host_pip_install(site_packages, "pip")
    pinned = version("langgraph")
    print(f"安装 langgraph=={pinned}")
    _host_pip_install(site_packages, f"langgraph=={pinned}")
    copy_runner(repo, dest)
    print("检查导入")
    probe = (
        "import graphcanvas.runner, langgraph, sys\n"
        "from pathlib import Path\n"
        "prefix = Path(sys.prefix).resolve()\n"
        "expected = Path(sys.argv[1]).resolve()\n"
        "raise SystemExit(0 if prefix == expected else 1)\n"
    )
    completed = subprocess.run(
        [str(python), "-c", probe, str(python_dir)],
        env=_clean_env(),
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if completed.returncode != 0:
        raise SystemExit(f"自带解释器检查失败，退出码 {completed.returncode}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dest", type=Path, required=True)
    parser.add_argument("--cache", type=Path, default=None)
    args = parser.parse_args(argv)
    repo = Path(__file__).resolve().parent.parent
    cache = args.cache or Path(tempfile.gettempdir()) / "graphcanvas-python-cache"
    cache.mkdir(parents=True, exist_ok=True)
    bundle(args.dest.resolve(), repo, cache)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
