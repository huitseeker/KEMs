"""Build independent downstream consumers and interleave release runs."""

import argparse
import csv
import itertools
from pathlib import Path
import random
import shutil
import statistics
import subprocess
import tarfile

HERE = Path(__file__).resolve().parent
MASTER = "959bbccf0df2f8addf234307dbbc2c6d5a3594b8"
PROPOSED = "3162dad5d353eb112f252b5a6a5b91ac0540531d"
REGISTRY = "d8bd657cc71dd988594d39283559933cd5e691d5"
ADAPTER = "1128fce43323350187ffda321718d08d94a9b78c"
FIPS = ("master", "proposed", "inline", "samplers")
MIDEN = ("registry", "adapter")


def checkout(repo, rev, dest):
    dest.mkdir(parents=True)
    with subprocess.Popen(
        ["git", "-C", repo, "archive", rev], stdout=subprocess.PIPE
    ) as git:
        with tarfile.open(fileobj=git.stdout, mode="r|") as archive:
            archive.extractall(dest, filter="data")
        if git.wait():
            raise RuntimeError(f"Could not export {rev} from {repo}")


def annotate(path, signatures, count):
    lines = path.read_text().splitlines(keepends=True)
    indices = [
        i
        for i, line in enumerate(lines)
        if line.startswith(signatures) and not line.rstrip().endswith(";")
    ]
    if len(indices) != count:
        raise ValueError(f"Unexpected function count in {path}")
    for i in indices:
        lines[i] = (
            lines[i][: len(lines[i]) - len(lines[i].lstrip())]
            + "#[inline]\n"
            + lines[i]
        )
    path.write_text("".join(lines))


def build(work, variant, vm):
    project = work / variant
    if variant in FIPS:
        suite = "fips"
        source = project / "kems"
        checkout(HERE.parent, MASTER if variant == "master" else PROPOSED, source)
        src = source / "ml-kem/src"
        if variant == "inline":
            annotate(
                src / "crypto.rs",
                tuple(
                    f"    fn {name}(&self," for name in ("g", "h", "j", "prf", "xof")
                ),
                5,
            )
        if variant == "samplers":
            annotate(
                src / "algebra.rs",
                (
                    "fn is_fips202<",
                    "pub(crate) fn matrix_sample_ntt<",
                    "pub(crate) fn sample_poly_vec_cbd<",
                ),
                3,
            )
            annotate(src / "crypto.rs", "pub(crate) fn prf_output<", 1)
    else:
        suite = "miden"
        source = project / "vm"
        checkout(vm, REGISTRY if variant == "registry" else ADAPTER, source)
        if variant == "adapter":
            subprocess.run(
                ["git", "apply", HERE / "adapter.patch"], cwd=source, check=True
            )
    (project / "src").mkdir()
    shutil.copyfile(HERE / f"{suite}.rs", project / "src/main.rs")
    shutil.copyfile(HERE / f"{suite}.toml", project / "Cargo.toml")
    shutil.copyfile(source / "Cargo.lock", project / "Cargo.lock")
    subprocess.run(
        ["cargo", "build", "--release", "--target-dir", "target"],
        check=True,
        cwd=project,
    )


def measure(work, suite, variants):
    orders = list(itertools.permutations(variants))
    orders *= 24 // len(orders)
    random.Random(500).shuffle(orders)
    with (work / f"{suite}.csv").open("x", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(
            ("round", "slot", "variant", "set", "operation", "iterations", "elapsed_ns")
        )
        for index, order in enumerate([variants] + orders):
            for slot, v in enumerate(order):
                binary = work / v / f"target/release/{suite}-perf"
                output = subprocess.check_output([binary], text=True)
                if len(output.splitlines()) != (15 if suite == "fips" else 36):
                    raise RuntimeError(f"Incomplete output for {v}")
                if index:
                    for row in csv.reader(output.splitlines()):
                        writer.writerow((index, slot, v, *row))


def summarize(work, suite, variants):
    data = {}
    with (work / f"{suite}.csv").open() as file:
        for row in csv.DictReader(file):
            key = row["set"], row["operation"]
            series = data.setdefault(key, {}).setdefault(row["variant"], {})
            series[int(row["round"])] = int(row["elapsed_ns"]) / int(row["iterations"])
    print(suite, "median us/op", *variants, "| paired changes in percent [Q1, Q3]")
    for key, series in data.items():
        if any(set(series[v]) != set(range(1, 25)) for v in variants):
            raise ValueError(f"Incomplete series for {key}")
        medians = [statistics.median(series[v].values()) / 1000 for v in variants]
        pairs = [(variants[0], variants[1])] + [(variants[1], v) for v in variants[2:]]
        changes = []
        for a, b in pairs:
            pct = [100 * (series[b][i] / series[a][i] - 1) for i in range(1, 25)]
            lo, m, hi = statistics.quantiles(pct, n=4, method="inclusive")
            changes.append(f"{m:+.2f} [{lo:+.2f}, {hi:+.2f}]")
        print(*key, *[f"{v:.3f}" for v in medians], "|", *changes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument(
        "--miden", type=Path, help="Local miden-vm checkout containing both commits"
    )
    parser.add_argument("--summarize", action="store_true")
    args = parser.parse_args()
    work = args.directory.resolve()
    if not args.summarize:
        work.mkdir()
        for variant in FIPS + (MIDEN if args.miden else ()):
            build(work, variant, args.miden)
        measure(work, "fips", FIPS)
        if args.miden:
            measure(work, "miden", MIDEN)
    summarize(work, "fips", FIPS)
    if (work / "miden.csv").exists():
        summarize(work, "miden", MIDEN)
