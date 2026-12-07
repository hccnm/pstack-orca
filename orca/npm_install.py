"""Install an immutable npm release outside npm's temporary execution cache."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from pstack import ENTRYPOINTS, public_name

PACKAGE = Path(__file__).resolve().parents[1]
VERSION = json.loads((PACKAGE / "package.json").read_text())["version"]


def prepare_release(data):
    releases = data / "releases"
    releases.mkdir(parents=True, exist_ok=True)
    release = releases / VERSION
    if release.is_dir():
        return release

    # Generated skill bodies contain absolute paths, so build at a permanent path.
    bundle = Path(tempfile.mkdtemp(prefix=VERSION + "-", dir=releases))
    try:
        for name in ("pstack", "cursor-team-kit"):
            shutil.copytree(PACKAGE / name, bundle / name)
        adapter = bundle / "orca"
        adapter.mkdir()
        for source in [PACKAGE / "orca/pstack.py", *(PACKAGE / "orca").glob("*.md")]:
            shutil.copy2(source, adapter / source.name)
        subprocess.run([sys.executable, str(adapter / "pstack.py"), "build"], check=True)
        try:
            release.symlink_to(bundle, target_is_directory=True)
        except FileExistsError:
            if not release.is_dir():
                raise
            shutil.rmtree(bundle)
    except BaseException:
        if not release.is_symlink() or release.resolve() != bundle:
            shutil.rmtree(bundle, ignore_errors=True)
        raise
    return release


def owned_entry(path, skill):
    if not path.is_symlink():
        return False
    target = path.resolve()
    if target.parts[-4:] != ("orca", ".runtime", "skills", skill):
        return False
    manifest = target.parents[1] / "plugin.json"
    return manifest.is_file() and json.loads(manifest.read_text()).get("name") == "pstack-orca"


def replace_link(path, target):
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        link = Path(temp) / "link"
        link.symlink_to(target, target_is_directory=True)
        os.replace(link, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("command", choices=["install"])
    parser.add_argument("--skills-dir", type=Path, default=Path.home() / ".agents/skills")
    args = parser.parse_args()
    data = (Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share") / "pstack-orca").resolve()
    release = prepare_release(data)
    current = data / "current"
    root = args.skills_dir.expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    entries = {}
    for skill in sorted((release / "orca/.runtime/skills").iterdir()):
        dest = root / public_name(skill.name)
        target = current / "orca/.runtime/skills" / skill.name
        if dest.is_symlink() and os.readlink(dest) == str(target):
            continue
        owned = owned_entry(dest, skill.name)
        if skill.name not in ENTRYPOINTS and not owned:
            continue
        if (dest.exists() or dest.is_symlink()) and not owned:
            parser.exit(1, f"Skill entry belongs to another installation: {dest}\n")
        entries[dest] = target

    replace_link(current, release)
    for dest, target in entries.items():
        replace_link(dest, target)
    print(f"pstack-orca {VERSION} installed. Skills directory: {root}")


if __name__ == "__main__":
    main()
