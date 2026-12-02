# Host-native validation

Run builds and tests directly on the host with the target JDK, or take them from the repository's CI run.
A Gradle or Maven build evaluates repository-controlled code.
When the repository or its wrapper is not trusted for host execution, run nothing there:
record a blocker and use an approved CI run as the evidence.

## Run

- Use a disposable worktree of the transformation branch, the exact target JDK and the repository's declared build tool.
- Keep credentials out of the build environment.
  Reach the network only for approved artifact mirrors.
- Record exact commands, JDK and build tool versions, exit codes, and test counts with failures, errors and skips.
  A successful compile alone proves nothing.
- Tests that need Docker, Testcontainers or another daemon-backed service are not run.
  Mark them skipped, name the suites and state the integration-coverage gap; never report them as passing.
- Keep raw logs and JUnit XML in the build workspace or CI run and cite where they live.
  Remove temporary build outputs afterwards.

## Comparable results with the CLI

Preflight the launcher, then record the baseline and the target from the same CI task configuration.
Pass the Java majors explicitly:

```bash
uv run --project tools/java-renew java-renew checks preflight --root <checkout> --runner <runner.json> \
  --baseline-java <current> --target-java <target> --output <preflight.json>
uv run --project tools/java-renew java-renew checks record --root <checkout> --runner <runner.json> \
  --preflight <preflight.json> --baseline-java <current> --target-java <target> --ci-run <run-id> \
  --build-log <log> --build-exit <n> --unit-log <log> --unit-exit <n> \
  --dependencies-log <log> --dependencies-exit <n> --unit-dir <junit-xml-dir> --output <result.json>
uv run --project tools/java-renew java-renew checks compare --root <checkout> \
  --baseline <baseline-result.json> --target <target-result.json> --output <comparison.json>
```

Run `record` once on the baseline (default branch, current JDK) and once on the target.
`compare` reports regressions in test counts and outcomes.
The CLI validates declared evidence; it does not execute builds or judge production readiness.
An unavailable or incompatible launcher is a blocker, not a reason to relax the comparison.

The `--output` JSON files go in the build workspace, outside `data/`, and are never committed.
Only the summary goes to `data/<tla>/evidence/<task_id>/<repo>.md`.

## Test discovery

Missing or zero-test results block the comparison.
When source tests are absent from the JUnit XML, or JUnit 4 and Jupiter tests are mixed,
repair discovery before comparing: keep the Vintage engine for JUnit 4 tests and align Surefire/Failsafe
or Gradle Test with the JUnit Platform.
A new engine must not strand the old tests.
When CI packages or publishes the application, check that the publication path still builds the artifact.

## Redaction

Reports can contain private coordinates, paths, endpoints or test data.
Redact them before writing the evidence summary, and never copy a literal secret into it.
Name the secret's owner and request rotation through the approved process.
