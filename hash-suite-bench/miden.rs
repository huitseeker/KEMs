use miden_crypto::kem::ml_kem::{DecapsulationKey, EncapsulationKey, ParameterSet, Suite};
use std::{hint::black_box as bb, time::Instant};
fn main() {
    for suite in Suite::ALL {
        for set in ParameterSet::ALL {
            let seed = [7u8; 64];
            let m = [42u8; 32];
            let dk = DecapsulationKey::from_seed(set, suite, &seed);
            let bytes = dk.encapsulation_key().to_bytes();
            let ek = EncapsulationKey::from_bytes(set, suite, &bytes).unwrap();
            let (ct, ss) = ek.encapsulate_internal(&m);
            assert_eq!(dk.decapsulate(&ct).unwrap().as_bytes(), ss.as_bytes());
            macro_rules! measure {
                ($op:literal,$expr:expr) => {{
                    for _ in 0..6 {
                        let _ = bb($expr);
                    }
                    let n = match set.k() {
                        2 => 150,
                        3 => 100,
                        _ => 65,
                    };
                    let t = Instant::now();
                    for _ in 0..n {
                        let _ = bb($expr);
                    }
                    println!(
                        "{}-{},{},{},{}",
                        suite,
                        256 * set.k(),
                        $op,
                        n,
                        t.elapsed().as_nanos()
                    );
                }};
            }
            measure!("keygen", DecapsulationKey::from_seed(set, suite, bb(&seed)));
            measure!(
                "import",
                EncapsulationKey::from_bytes(set, suite, bb(&bytes)).unwrap()
            );
            measure!("encap", bb(&ek).encapsulate_internal(bb(&m)));
            measure!("decap", bb(&dk).decapsulate(bb(&ct)).unwrap());
            measure!("polys", bb(&ek).encryption_polynomials());
            measure!(
                "samples",
                bb(&ek).for_each_encryption_sample(bb(&m), |bytes, p| {
                    bb(bytes);
                    bb(p);
                })
            );
        }
    }
}
