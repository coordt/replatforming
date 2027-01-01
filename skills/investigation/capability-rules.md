# Rules every capability investigation shares

Every `capability-<id>.md` investigation follows these,
so that the same doubtful case gets the same answer in each report.

## Scope

- **A repository that doesn't exist yet** is named under `Scope and provenance`.
  It gets no section and no entry in the evidence block.
  "Every listed repository" and "every in-scope repository" mean those that exist, in the report,
  the evidence block and the completion criteria.
- **An existing repository with no checkout** is reported as missing, and its entry is `unknown`.

## Doubtful cases

1. **Code that is wired but never called** is `activation: unknown`, and the report asks the application team.
   The team may use it through code that this copy doesn't hold.
   `inactive` is for a dependency or setting that no code or configuration wires up.
2. **A repository that only deploys an external artifact** has a capability only if its own files configure it.
   Otherwise it is `absent`, and the report says that the artifact wasn't inspected.
3. **A library whose source isn't available** makes an entry `unknown` only when some configuration
   or code of the repository points to the capability.
4. **A client-side role check** isn't `security`: it protects nothing.
   Record it in `authorization` with `check_level: user_interface`.
5. **One repository with several mechanisms, only some active,** is `active`, and its entry lists only the active ones.
   Describe the rest in the text.
6. **An `unknown` entry** still lists the `mechanisms` and `consumers` it knows about.
7. **A finding that rests on how a framework behaves by default** is marked as an inference.

[Settling unknowns](../../docs/flow-discovery.md#settling-unknowns) says how an `unknown` gets its answer.

## Citations

Cite findings in the format in [citations.md](citations.md).
