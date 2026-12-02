---
name: java21_upgrade
description: Upgrade one repository from Java 17 and Spring Boot 2.7 to Java 21 and Spring Boot 3.5. Use for the java21_upgrade task.
---

# Java 21 upgrade

Follow [contract.md](contract.md) for the inputs check, the baseline, the branch and the report.
This skill is the change in step 3, scoped to the `java21_upgrade` readiness check:
the mirror builds green on Java 21 and Spring Boot 3.5.
Change nothing else.

## Targets

- Java 21 for source release, compiler and test JVM.
- Spring Boot 3.5.x, the newest patch that supports Java 21, which brings Spring 6 and Jakarta EE.
- Gradle and Maven: the lowest version that runs Boot 3.5 on the JDK toolchain.

## Steps

1. Read `data/<tla>/evidence/inventory-java.md` (see [inventory-java](../investigation/inventory-java.md)).
   The repository must already build on Java 17 and Boot 2.7 (`java17_upgrade`); if it does not,
   record a blocker and stop.
   A repository already on Java 21 and Boot 3.5 is `not_needed`.
2. Plan the route with [JDK migration](java/jdk-migration.md) and [dependencies](java/dependencies.md),
   including the Boot 3 migration guide and the Jakarta namespace change.
3. Make the change in this order: build and toolchain, compatible dependencies, source and API fixes, packaging and CI.
   Use type-aware recipes per [builds and recipes](java/build-and-recipes.md).
4. Validate with [host validation](java/host-validation.md) and [verification](java/verification.md).
   Fix only the components incompatible with Java 21 and Boot 3.5 per [remediation](java/remediation.md);
   leave the rest to `dependency_upgrade`.

Done when the build is green on JDK 21, the discovered test count is not below the baseline,
and the evidence summary is written.
