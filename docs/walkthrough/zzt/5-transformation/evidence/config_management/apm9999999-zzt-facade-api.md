# config_management: apm9999999-zzt-facade-api

outcome: needs_review

**Synthetic.** Nothing was run.

Ticket 93, second run. Branch `appmod/config_management`, last commit `7ac4d19`.

## Build and tests

| | Tests | Command | JDK |
| --- | --- | --- | --- |
| Baseline | 21 passed | `./gradlew clean build` | 17 |
| With the change | 22 passed | `./gradlew clean build` | 17 |

The new test confirms that the management endpoints refuse a request with no token.

## Result

Every setting in `target_state.yaml` is read from where the target state puts it.
That now includes `acme.management.security.enabled`, as a Helm value.

## Versions

None selected.

## Compatibility flags

None.

## Blockers

None.
