"""Build the zip streamers download: the engine, the built panel and the start scripts. Needs Node and pnpm."""

import subprocess
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).parent
KEEP = ("ClipChaser.bat", "start.sh", "README.md", "README.tr.md", "LICENSE", "engine/")
SKIP = ("engine/tests/",)


def main() -> None:
    subprocess.run("pnpm install --frozen-lockfile && pnpm build", cwd=ROOT / "web", shell=True, check=True)
    version = tomllib.loads((ROOT / "engine/pyproject.toml").read_text("utf-8"))["project"]["version"]
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    files = [f for f in tracked if f.startswith(KEEP) and not f.startswith(SKIP)]
    files += [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "engine/clipchaser/web").rglob("*")) if p.is_file()]
    out = ROOT / "dist" / f"ClipChaser-{version}.zip"
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name in files:
            info = zipfile.ZipInfo.from_file(ROOT / name, f"ClipChaser/{name}")
            info.compress_type = zipfile.ZIP_DEFLATED
            if name.endswith(".sh"):
                info.create_system, info.external_attr = 3, 0o100755 << 16  # Windows does not record "executable"
            z.writestr(info, (ROOT / name).read_bytes())
    print(f"{out} ({out.stat().st_size / 1e6:.1f} MB, {len(files)} files)")


if __name__ == "__main__":
    main()
