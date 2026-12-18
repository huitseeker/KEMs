use ml_kem::{Fips202, HashSuite, MlKem768, ParameterSet};
fn is_fips202<S: HashSuite>(_: &S) -> bool {
    use core::any::TypeId;
    TypeId::of::<S>() == TypeId::of::<Fips202>()
}
#[inline(never)]
pub fn selected() -> bool {
    is_fips202(&MlKem768::hash_suite())
}
