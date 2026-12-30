# config_management: apm9999999-zzt-facade-api

outcome: needs_decision

**Synthetic.** Nothing was run.
The library and its setting are real. How ZZT uses them is made up.

Ticket 93. Branch `appmod/config_management`, last commit `e3b2f60`.

## Build and tests

| | Tests | Command | JDK |
| --- | --- | --- | --- |
| Baseline | 17 passed | `./gradlew clean build` | 17 |
| With the change so far | 17 passed | `./gradlew clean build` | 17 |

## Result

Every setting in `target_state.yaml` is read from where the target state puts it.
The work is not finished, because of the blocker below.

## Versions

None selected.

## Compatibility flags

None.

## Blockers

### A setting that the target state doesn't have

| | |
| --- | --- |
| **Affected** | `acme.management.security.enabled`, read by the library `acme-management-guard` 1.0.3 |
| **What it does** | Protects the management endpoints. It is off when nothing sets it. |
| **Today** | PCF sets it to on, through the environment variable `ACME_MANAGEMENT_SECURITY_ENABLED`, in every environment. |
| **Also uses the library** | `apm9999999-zzt-api`, and `apm9999999-zzt-zuul-server`, which doesn't migrate |
| **Attempted** | Searched `target_state.yaml` and the `config` answers. Neither names it. |
| **Next action** | Somebody decides where the setting goes, for both repositories that migrate. |

Without a decision, the management endpoints would be open on CKP and nothing would report it.
