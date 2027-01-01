---
name: replatform-capability-application-logging
description: "Investigate application logging (file appenders, syslog drains, console) across a TLA's repositories and write cited capability evidence without choosing the target design."
---

# Application logging investigation

Produce `data/<tla>/evidence/capability-application-logging.md`.
This is evidence for discovery, not an approved design and not a change to `tla_info.yaml`.
The capability is `application_logging` in `reference/capabilities.yaml`;
its `detects` lists the mechanisms to look for.

Read [capability-rules.md](capability-rules.md) first:
it settles the doubtful cases and the citation format for every capability investigation.

## Inputs and scope

1. Read `data/<tla>/tla_info.yaml` for the application, infrastructure and isolation-zone repositories.
   Resolve each to a local checkout and report missing checkouts.
2. Read existing evidence for the TLA, especially `inventory-configuration.md`, and cite it.

`runtime_behavior.logging_destination` records the same fact as an inventory field.
This investigation records it as a **mechanism** that feeds the `capability_disposition` item;
it does not change that field.

## Evidence to collect

For each repository:

- **File appender** (`file_appender`): Logback or Log4j appenders that write to a local file
  (`FileAppender`, `RollingFileAppender`, `<file>` or `<fileNamePattern>` in `logback*.xml`,
  `log4j*.xml` or `log4j2*.xml`), and `logging.file.name` or `logging.file.path` configuration.
- **Syslog drain** (`syslog_drain`): a PCF syslog drain
  (a user-provided service with a `syslog_drain_url`) or a syslog appender (`SyslogAppender`, `SyslogHandler`).
- **Console** (`console`): stdout or stderr output
  (`ConsoleAppender`, `System.out`, `System.err`), with no file or syslog appender active.
  A `console` finding means the repository already logs to stdout.
- For each destination: the logging framework and its configuration file, the log level, and the log format
  (plain text or structured JSON).
- Appenders defined in configuration but not attached to any logger.

Record a destination declared but never attached as `present` and `inactive`.
Keep source defaults separate from effective environment values.

## Write the report

Use these sections: `Scope and provenance`, one `## <repository>` section per listed repository,
`Unknowns and conflicts`.
Use a compact table per repository (`Destination`, `Framework`, `Configuration`, `Format`, `Evidence`).
Say `none found in source` for a repository with nothing.
Cite each finding once in the format in [citations.md](citations.md).

On rerun, refresh affected repositories, preserve unrelated findings,
and flag conflicts rather than overwriting either side.

## Evidence block

End the report with this fenced YAML block.
It alone governs whether the capability is listed in `current_state` (`../../docs/flow-discovery.md`).
List every in-scope repository.
`applicability` is `present`, `absent` or `unknown`.
A `present` entry has `activation`: `active`, `inactive` or `unknown`.
A `present` and `active` entry lists its `mechanisms`,
each from the `detects` of `application_logging` in `reference/capabilities.yaml`, and at least one consumer `file`.
Any `unknown` fails the discovery phase gate (`docs/data-phase-gate.md`),
so name the missing artifact or owner under `Unknowns and conflicts`.
A mechanism not in `detects` is a catalog change first (`docs/adding-a-capability.md`).

```yaml
capability: application_logging
repositories:
  repo-a: {applicability: present, activation: active, mechanisms: [file_appender], consumers: [{file: src/main/resources/logback-spring.xml}]}
  repo-b: {applicability: absent}
```
