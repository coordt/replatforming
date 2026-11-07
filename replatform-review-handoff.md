# Replatforming docs review

## Known leftovers

- The LDAP and identity investigation docs read infrastructure and isolation-zone repositories from `tla_info.yaml`, which lists only application repositories. Those URLs now come from the `infrastructure` decision.
- `investigation/phase-configuration-inventory.md` and the identity doc still name older schema fields, such as `scope.shared_services.key_vault`.
- Flow's end state includes data migration, cutover, and decommissioning, but Flow doesn't define them yet. That is under Process improvements below.
- The catalog entries for capabilities and the `reference/` layout don't exist yet, so `status`, `replaces`, and the contract rules are examples.

## Design risks

- **Secrets in evidence:** the value-free rule doesn't cover `evidence/`, which stores raw material. Add a secret scan before commit.

## Process improvements

- **Prove it on a thin slice first.** The tools, rules, and catalogs don't exist yet. Run config only, on one TLA, end to end before finalizing the LDAP and authorization schemas.
- **Define the back half.** Add environment promotion, data migration, cutover, rollback, and decommissioning. Reconsider deferring CI/CD and batch jobs ([Deferred](docs/data-deferred.md#deferred)), since both can block a migration.
- **Make verification concrete.** Each capability rule should define its own check. LDAP records are already a contract, so they could generate tests.
- **Make discovery visible.** Investigations have no tickets. Add a ticket per investigation or a generated status report.
- **Add bulk accept to the decision tool,** excluding any `is_secret: unknown` item. *Those items now have no destination suggestion, so bulk accept would skip them anyway.*
