# Worked Examples & Formatting Templates

## Example 1: Unit Reconciliation + Disjoint Scope (Pair A)

Two papers report seemingly different numbers for `Drug-X`:
- `paper-alpha-2024`: `120 ms` latency reduction (`adult-icu`, `eu-central`) and `78.5 %` efficacy (`pediatric-cohort`, `nordic`).
- `paper-beta-2024`: `0.12 s` latency reduction (`adult-icu`, `eu-central`) and `42.0 %` efficacy (`geriatric-cohort`, `us-east`).

**Court Ruling**:
- Latency: `UNIT_RECONCILED` (`120 ms == 0.12 s`).
- Efficacy: `SCOPE_DISJOINT` (`pediatric-cohort` / `nordic` vs `geriatric-cohort` / `us-east`).

## Example 2: ATMS Belief Surgery (Pair B)

`preprint-gamma-2025` reports `450 ms` latency reduction in `adult-icu` (`eu-central`).
- Before retraction: Belnap state is `CONTESTED`, ATMS nogood is `{A:paper-alpha-2024, A:preprint-gamma-2025}`.
- After `fof revise preprint-gamma-2025 --reason "Clock drift retraction"`: `Drug-X | latency_reduction` returns to `TRUE` (`0.12 s`), and efficacy claims remain `TRUE` with zero collateral damage.
