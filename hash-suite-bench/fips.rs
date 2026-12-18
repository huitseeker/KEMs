use ml_kem::{B32, Decapsulate, DecapsulationKey, EncapsulationKey, KeyExport, Seed};
use std::{hint::black_box as bb, time::Instant};
macro_rules! measure {
    ($size:literal,$op:literal,$expr:expr) => {{
        for _ in 0..12 {
            let _ = bb($expr);
        }
        let n = match $size {
            512 => 650,
            768 => 400,
            _ => 250,
        };
        let t = Instant::now();
        for _ in 0..n {
            let _ = bb($expr);
        }
        println!("{},{},{},{}", $size, $op, n, t.elapsed().as_nanos());
    }};
}
macro_rules! run {
    ($size:literal,$ty:ty) => {{
        type P = $ty;
        let seed = Seed::from([7u8; 64]);
        let m = B32::from([42u8; 32]);
        let dk = DecapsulationKey::<P>::from_seed(seed);
        let pk = dk.encapsulation_key().to_bytes();
        let ek = EncapsulationKey::<P>::new(&pk).unwrap();
        let (ct, ss) = ek.encapsulate_deterministic(&m);
        assert_eq!(dk.decapsulate(&ct), ss);
        let mut bad = ct;
        bad[32] ^= 1;
        assert_ne!(dk.decapsulate(&bad), ss);
        measure!($size, "keygen", DecapsulationKey::<P>::from_seed(bb(seed)));
        measure!(
            $size,
            "import",
            EncapsulationKey::<P>::new(bb(&pk)).unwrap()
        );
        measure!($size, "encap", bb(&ek).encapsulate_deterministic(bb(&m)));
        measure!($size, "decap", bb(&dk).decapsulate(bb(&ct)));
        measure!($size, "reject", bb(&dk).decapsulate(bb(&bad)));
    }};
}
fn main() {
    run!(512, ml_kem::MlKem512);
    run!(768, ml_kem::MlKem768);
    run!(1024, ml_kem::MlKem1024);
}
