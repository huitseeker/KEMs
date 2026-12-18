"""Measure the stock parameter sets with matching Cargo features."""

import argparse
from pathlib import Path
import shutil
import subprocess

import run

CURRENT = "3526d10162118a9fe7694c12c92fa4e5a74e6ada"
REVISIONS = {"master": run.MASTER, "current": CURRENT, "original": run.PROPOSED}
PROFILES = {
    "default": '["alloc"]',
    "hazmat": '["alloc","hazmat"]',
    "zeroize": '["alloc","hazmat","zeroize"]',
}


def build(directory, flags):
    project = directory / "build"
    for name, rev in REVISIONS.items():
        # Use the same absolute source paths for each variant and start with a fresh target.
        run.checkout(run.HERE.parent, rev, project / "kems")
        (project / "src").mkdir()
        shutil.copyfile(run.HERE / "fips.rs", project / "src/main.rs")
        shutil.copyfile(project / "kems/Cargo.lock", project / "Cargo.lock")
        manifest = (run.HERE / "fips.toml").read_text()
        (project / "Cargo.toml").write_text(manifest.replace(PROFILES["zeroize"], flags))
        subprocess.run(
            ["cargo", "build", "--release", "--target-dir", "target"],
            check=True,
            cwd=project,
        )
        project.rename(directory / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--summarize", action="store_true")
    args = parser.parse_args()
    work = args.directory.resolve()
    variants = tuple(REVISIONS)
    if not args.summarize:
        work.mkdir()
        for profile, flags in PROFILES.items():
            build(work / profile, flags)
        for profile in PROFILES:
            run.measure(work / profile, "fips", variants)
    for profile in PROFILES:
        print(profile, PROFILES[profile])
        run.summarize(work / profile, "fips", variants)
