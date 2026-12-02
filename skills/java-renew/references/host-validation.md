# Host-Native Validation Evidence

Java Renew requires no container runtime.
Run skill checks and approved application validation directly on the host.
A `Dockerfile` may still be an application migration target,
but it is never a Java Renew test runner or workflow prerequisite.
For TLA work, `<repository-root>` means `discovery-data/<tla>/repositories/<repository>/`.

## Skill regression checks

From the control-plane repository root,
run the Python regression suite with `uv` and compile/execute its Java fixture with the configured JDK:

```sh
uv run --no-project --python 3.12 python -m unittest discover \
  -s .agents/skills/java-renew/scripts -p 'test_*.py' -q
bash scripts/install-java.sh 21
export JAVA_HOME="$HOME/opt/java/21"
export PATH="$JAVA_HOME/bin:$PATH"
java -version
mkdir -p <repository-root>/evidence/java21-sb35-fixture
javac --release 21 -d <repository-root>/evidence/java21-sb35-fixture \
  .agents/skills/java-renew/tests/fixtures/Fixture.java
java -cp <repository-root>/evidence/java21-sb35-fixture Fixture
```

Use the requested Java major and matching destination prefix instead of `21` and `java21-sb35`
for a target-specific fixture.
Keep class files under `<repository-root>/evidence/`.
The installer selects the requested major and may install its latest available patch.
Record the observed full JDK version.

## Application builds and tests

Run host-native application builds only
after the user approves executing the repository's build logic in the assessment decision file.
Use a disposable Use a disposable checkout/worktree at `<repository-root>/evidence/<prefix>-validation-worktree/` with
the exact approved Java target and the repository's declared build tool and CI task configuration.
Keep durable logs, JUnit XML, summaries,
and generated evidence under `<repository-root>/evidence/` with the target prefix in each filename.
Keep credentials out of the build environment.
Use network access only to approved artifact mirrors and only when authorized.
Remove temporary build outputs after collecting the validation evidence.

A Gradle or Maven build evaluates repository-controlled code.
If the repository or its wrapper is not trusted for host execution, do not run it;
report the gate as blocked and use an approved external CI run as evidence instead.
Record exact commands, JDK and build-tool versions, exit codes, test counts, failures, errors, skips,
and artifact paths.
A successful compile alone does not establish a successful migration.

Tests that require containerized databases, Testcontainers, or a daemon-backed service are not run.
Mark them skipped or blocked, name the affected suites, and state the integration-coverage gap.
Do not replace missing results with a passing status or an unverified mock.

## Evidence helper

The read-only `checks.py` helper can preflight an approved launcher and record machine-readable evidence
for standalone projects.
Invoke it with `uv`:

```sh
uv run --no-project --python 3.12 python <skill>/scripts/checks.py preflight \
  --root <project> --runner <runner.json> --output <preflight.json>
uv run --no-project --python 3.12 python <skill>/scripts/checks.py record \
  --root <project> --runner <runner.json> --preflight <preflight.json> \
  --output <evidence.json> <actual-result-arguments>
```

This helper validates declared evidence and hashes; it does not execute builds, parse test truth,
or certify production readiness.
It is for standalone projects; the TLA workflow writes its own evidence under `<repository-root>/`.
An unavailable or incompatible launcher is a blocker, not a reason to weaken the evidence gate.

## Private evidence review

Never place credentials in build environments or retain them in logs.
Review reports before sharing: they may contain private coordinates, local paths, endpoints, or test data.
The existing `scrub_evidence.py` helper reads standalone `.java-modernize/` output; for TLA evidence,
create a redacted review copy under `<repository-root>/evidence/` and manually verify it.
Redaction changes hashes, so keep approval-bound originals unchanged and never treat a redacted copy
as validation evidence.
