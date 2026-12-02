---
name: java17_upgrade
description: Upgrade one repository to Java 17 and Spring Boot 2.7. Use for the java17_upgrade task.
---

# Java 17 upgrade

Follow [contract.md](contract.md) for the inputs check, the baseline, the branch and the report.
This skill is the change in step 3, scoped to the `java17_upgrade` readiness check:
the mirror builds green on Java 17 and Spring Boot 2.7.
Change nothing else.

## Targets

- Java 17 for source release, compiler and test JVM.
- Spring Boot 2.7.x, the newest patch that supports Java 17, pinned where the build owns it (parent, BOM or plugin).
- Gradle and Maven: keep the current version unless it cannot run on a JDK that builds Java 17.

## Steps

1. Read `data/<tla>/evidence/inventory-java.md`
   (see [inventory-java](../investigation/inventory-java.md))
   for the repository's current Java, Spring Boot and build tool.
   A repository already on Java 17 and Boot 2.7 is `not_needed`: report that and stop.
2. Plan the route with [JDK migration](java/jdk-migration.md) and [dependencies](java/dependencies.md).
   Boot 1.x goes through 2.7; stop at 2.7.
3. Make the change in this order: build and toolchain, compatible dependencies, source and API fixes, packaging and CI.
   Use [builds and recipes](java/build-and-recipes.md).
4. Validate with [host validation](java/host-validation.md) and [verification](java/verification.md).
   Fix only the components incompatible with Java 17 and Boot 2.7 per [remediation](java/remediation.md);
   leave the rest to `dependency_upgrade`.

Done when the build is green on JDK 17, the discovered test count is not below the baseline,
and the evidence summary is written.
