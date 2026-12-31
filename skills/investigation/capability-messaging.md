---
name: replatform-capability-messaging
description: "Investigate message broker use (Kafka, Solace) across a TLA's repositories and write cited capability evidence without choosing the target design."
---

# Messaging investigation

Produce `data/<tla>/evidence/capability-messaging.md`.
This is evidence for discovery, not an approved design and not a change to `tla_info.yaml`.
The capability is `messaging` in `reference/capabilities.yaml`; its `detects` lists the mechanisms to look for.

Read [capability-rules.md](capability-rules.md) first:
it settles the doubtful cases and the citation format for every capability investigation.

## Inputs and scope

1. Read `data/<tla>/tla_info.yaml` for the application, infrastructure and isolation-zone repositories.
   Resolve each to a local checkout and report missing checkouts.
2. Read existing evidence for the TLA, especially `inventory-configuration.md`, and cite it.

`integrations[].protocol` records the same facts as free-form inventory text.
This investigation records them as **mechanisms** that feed the `capability_disposition` item;
it does not change that field.
The default suggestion is `retain`: moving to a managed broker is a per-TLA infrastructure decision,
not a fact the code shows.

## Evidence to collect

For each repository:

- **Kafka** (`kafka`): `kafka-clients`, `spring-kafka`, `spring-cloud-stream-binder-kafka`, `KafkaTemplate`,
  `@KafkaListener`, `KafkaProducer` and `KafkaConsumer`, and `spring.kafka.*` configuration.
  Also Kafka Connect: connector files (`connector.class`, `topics`) and worker configuration.
  A connector runs outside the application, so record which pipeline or script deploys it.
- **Solace** (`solace`): `solace-jms-spring-boot-starter`, `sol-jcsmp`, `spring-cloud-stream-binder-solace`,
  `JmsTemplate` or `@JmsListener` against a Solace connection factory,
  and `solace.jms.*` or `solace.java.*` configuration.
- For each broker, **record the mechanism per repository** and whether the repository **publishes, consumes or both**.
- For each topic or queue: its name, direction, consumer group or durable subscription, and the serialization format.
- Test or embedded brokers used only in tests: `present` and `inactive`.

Keep source defaults separate from effective environment values.

## Write the report

Use these sections: `Scope and provenance`, one `## <repository>` section per listed repository,
`Unknowns and conflicts`.
Use a compact table per repository (`Broker`, `Direction`, `Topic or queue`, `Group or subscription`, `Evidence`).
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
each from the `detects` of `messaging` in `reference/capabilities.yaml`, and at least one consumer `file`.
Any `unknown` fails the discovery phase gate (`docs/data-phase-gate.md`),
so name the missing artifact or owner under `Unknowns and conflicts`.
A mechanism not in `detects` is a catalog change first (`docs/adding-a-capability.md`).

```yaml
capability: messaging
repositories:
  repo-a: {applicability: present, activation: active, mechanisms: [kafka], consumers: [{file: src/main/java/example/OrderEvents.java}]}
  repo-b: {applicability: absent}
```
