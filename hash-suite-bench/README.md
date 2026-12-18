# ML-KEM hash suite benchmarks

On an Apple M4 Max, the [proposal](https://github.com/huitseeker/KEMs/commit/3162dad5d353eb112f252b5a6a5b91ac0540531d) took **2.1–3.2% longer to encapsulate** and **3.0–3.3% longer to decapsulate** than [RustCrypto master](https://github.com/RustCrypto/KEMs/commit/959bbccf0df2f8addf234307dbbc2c6d5a3594b8) across the three standard parameter sets. Neither set of inline hints consistently recovered that difference.

## Standard ML-KEM

Each cell shows the median paired change in elapsed time for a release-mode consumer. Positive values mean slower. The first column compares the proposal to master. The last two columns compare separate experiments to the proposal.

| Operation | Proposal vs master | Inline five hash methods | Inline four sampling helpers |
|---|---:|---:|---:|
| 512 key generation | +4.37% | −3.98% | −4.68% |
| 512 encapsulation | +2.42% | +3.28% | +2.22% |
| 512 decapsulation | +3.26% | +0.56% | +0.74% |
| 768 key generation | +1.13% | −1.41% | −1.71% |
| 768 encapsulation | +2.12% | +1.97% | +3.47% |
| 768 decapsulation | +3.22% | +0.23% | −0.24% |
| 1024 key generation | +1.71% | −1.23% | −1.70% |
| 1024 encapsulation | +3.17% | −0.59% | −0.98% |
| 1024 decapsulation | +2.95% | −0.75% | −1.08% |

The `inline` build adds `#[inline]` to the five `Fips202` methods. The `samplers` build applies it to `is_fips202`, `matrix_sample_ntt`, `sample_poly_vec_cbd` and `prf_output`. For the downstream executable, Mach-O `__text` measured 306,984 bytes for master, 305,384 for the proposal, 308,648 for `inline` and 302,888 for `samplers`.

The parallel implementation constructs SHAKE states directly. The type check selects it only for the built-in suite. In the [isolated selector](dispatch.rs), the compiler reduced the check for ML-KEM-768 to `mov w0, #1` and `ret`. The optimized consumer IR also showed no remaining type comparison in the sampler bodies. These observations do not establish the cause of the timing difference.

## Miden integration

The [registry experiment](https://github.com/0xMiden/miden-vm/commit/d8bd657cc71dd988594d39283559933cd5e691d5) implements Eidos lattice operations locally. The [adapter](adapter.patch) uses [its parent VM revision](https://github.com/0xMiden/miden-vm/commit/1128fce43323350187ffda321718d08d94a9b78c) with the proposal and converts PRF bytes supplied by the caller. This comparison includes changes to the wrapper and arithmetic. It cannot isolate dispatch overhead.

| Eidos operation | Registry experiment, µs | Adapter, µs | Paired change |
|---|---:|---:|---:|
| 512 encapsulation | 10.639 | 3.505 | −67.13% |
| 512 decapsulation | 17.903 | 6.328 | −64.79% |
| 768 encapsulation | 14.602 | 4.543 | −68.79% |
| 768 decapsulation | 24.359 | 8.338 | −65.94% |
| 1024 encapsulation | 18.743 | 5.746 | −69.61% |
| 1024 decapsulation | 31.726 | 11.144 | −65.28% |

In this same VM comparison, FIPS encapsulation took 5.1–7.1% longer and decapsulation took 2.5–6.0% longer. The [full results](results/summary.txt) also cover public key import, modified ciphertexts in the direct benchmark, and Miden's polynomial extraction and sample generation. These are native timings. They exclude VM execution and proving.

## Reproduce

The recorded run used rustc 1.100.1 (20ddd0171), LLVM 23.1.5, `aarch64-apple-darwin` and Cargo's release profile on December 18, 2026. The direct benchmark enables `alloc`, `hazmat` and `zeroize`. Each build uses an independent target directory. The drivers use fixed inputs, check round trips and time batches with `black_box`. Encapsulation reuses an imported key. Repeating inputs here serves measurement only.

After a warmup round the runner shuffles 24 balanced orders with seed 500. Every FIPS permutation occurs once and each Miden order occurs 12 times. Each row in [fips.csv](results/fips.csv) and [miden.csv](results/miden.csv) records a batch. The summary reports median microseconds per operation, then the median and quartiles of within-round percentage changes. These quartiles describe variation across rounds. Code layout, clock frequency and background load can affect small differences.

Run from this directory with Python 3.12 or newer, Rust and Git. The runner exports pinned commits into a fresh directory. It leaves the builds there for inspection. Use a full checkout with the commits in [run.py](run.py) available locally.

```sh
python3 run.py results --summarize
python3 run.py /tmp/kem-direct
```

To include the optional Miden comparison, supply a checkout with both VM commits. Fetch them if needed.

```sh
git -C /path/to/miden-vm fetch https://github.com/0xMiden/miden-vm.git 1128fce43323350187ffda321718d08d94a9b78c d8bd657cc71dd988594d39283559933cd5e691d5
python3 run.py /tmp/kem-both --miden /path/to/miden-vm
```

To inspect the downstream LLVM IR and the isolated selector after the direct run, use the following commands. The outer function in the probe has `#[inline(never)]` so it remains visible in the assembly.

```sh
cd /tmp/kem-direct/proposed
cargo rustc --locked --release --bin fips-perf -- --emit=llvm-ir
cp "$OLDPWD/dispatch.rs" src/lib.rs
cargo rustc --locked --release --lib -- --emit=asm
find target/release \( -name '*.ll' -o -name '*.s' \)
```
