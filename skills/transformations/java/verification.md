# Verification

Scale test selection to the affected system.
Reuse the project's own gates; this skill cannot set an organization's acceptance thresholds or authorize a rollout.
Anything not run is reported as unverified.

## What to check

| Check | Minimum evidence |
| --- | --- |
| Baseline | Current JDK vendor and patch, command, exit status, module/profile/test counts and known failures before any change. |
| Build | Clean full build of the affected modules on the target JDK, resolved plugin versions, no compiler failures hidden by flags. |
| Unit | Tests discovered and run, with failures, errors and skips; the count is not below the baseline, and any decrease is explained. |
| Integration | Database, messaging, HTTP and identity tests that run without a container daemon; name the ones that cannot. |
| Runtime | The packaged artifact starts on the target JDK with its production flags, agents and probes. |
| Dependencies | Resolved graph, exact versions, and dated primary sources for support status (see [remediation](remediation.md)). |
| Security | Advisory coverage per [remediation](remediation.md), with a rescan of the final resolved inputs. |
| Compatibility | API, wire, database and serialization fixtures; `jdeps --jdk-internals` and `jdeprscan` findings per [JDK migration](jdk-migration.md), each with a disposition. |

Rerun the affected build and tests at each checkpoint.
At the end run the clean build and the full matrix.
Capture real exit codes, and look for zero-test success, skipped profiles, flaky retries and ignored failures.

## Configuration and profiles

When Spring Boot, Cloud Config or service discovery changes, list the active profiles and configuration sources
(bootstrap, `application-{profile}`, environment, secret stores).
Compare property precedence and required keys before and after.
Run a credential-free context test for each supported profile, using inert values.
Injected credentials and platform substitutions cannot be proven by it:
leave them as pending external gates on the ticket.

## Optional OSV scan

`osv-scan` runs the offline, Dockerized OSV scanner over a Gradle lockfile or SBOM, or a built local image:

```bash
uv run --project tools/java-renew java-renew osv-scan --source <dir>
uv run --project tools/java-renew java-renew osv-scan --image <image>
```

`--update-db` downloads the advisory database first; check its age and package coverage before reading a clean result.
Findings, scanner errors and zero discovered packages are three distinct results, and none is a clean pass.
A POM-only scan omits test and managed dependencies; scan a resolved lockfile or SBOM as well.
OSV does not replace the organization's SCA, license and TLS requirements.

## Report

The evidence summary states the outcome per check above: passed, failed, skipped or unavailable, with counts.
List open risks, compatibility flags with owner and expiry, and pending external gates.
A rollback note names the previous artifact to redeploy and any schema or data change that cannot be reversed.
Publishing and deployment are outside this task.
