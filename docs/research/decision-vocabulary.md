# Decision vocabulary: prior art, candidate terms, and other overloaded words

Research note for the planning-DAG review (branch `docs/planning-dag`, see `planning-dag-review-handoff.md`).
The word "decision" names six different things in the repo.
This note collects how established vocabularies split definition, instance, sub-question, answer and proposal,
maps each sense to candidate terms, and sweeps the repo for other overloaded words.
Nothing in the repo was changed.
Line numbers (`L`) are at commit `5d97c8b` plus the working tree of this branch.

Already agreed with the user: **Decision** is the per-TLA instance (sense 2 below).
Everything in [Recommendation](#d-recommendation) is a recommendation.
Everything else is a cited fact unless marked otherwise.

## Summary

| Count | What |
| --- | --- |
| **6** | Senses of "decision" (plus 3 derived uses: `pending_decision`, `decided:`, "decision task") |
| **3** | Things literally named `decisions`: the `data/<tla>/decisions/` directory, the human-answer map in each file, and the top-level key of `reference/decisions.yaml` (L34) |
| **2** | Different completion predicates for one Decision: "made" (data-decisions.md L67) and "passes" (data-phase-gate.md L11) |
| **1** | Dangling item reference caused by an overloaded id prefix: `authorization.external_user_identity` (readiness-checks.yaml L187, L196, L205) names no item; the real id is `external_user_identity.{tla}` (decisions.yaml L383) |
| **12** | Other terms with genuinely distinct senses (section C) |

Headline findings:

- **The closest analogue is FHIR's Questionnaire / QuestionnaireResponse pair**:
  a subject-independent definition with nested `item`s,
  and a per-subject response whose items hold `answer`s and point back by `linkId`.
  That maps one-to-one onto catalog entry / decision file / item / item id / human answer.
- **No standard uses "type" for the definition side.**
  FHIR says *definition*, JSON Schema says *schema*, BPMN says *process* vs *process instance*,
  DMN's `Decision` is itself the definition.
  "Decision type" is still workable, but the glossary already lists "Task type" under _Avoid_
  for the parallel task concept (GLOSSARY.md L39-41), so adopting it breaks symmetry unless tasks follow.
- **DMN and BPMN both reserve "decision" for the definition or for a flow branch**, never for a per-subject instance.
  That is a reason to define the term explicitly in the glossary, not to abandon the agreed choice.
- **schema.org's `suggestedAnswer` / `acceptedAnswer`** is a direct precedent
  for the repo's `suggestions` / `decisions` maps, and supports calling the human's entry an **answer**.
- **The worst other overloads are `stale`/`obsolete`/`status`** (three status vocabularies sharing words), **`section`**
  (a part-environment-repository slice vs the field list in catalog `sections:`),
  **`rule`** (glossary Rule vs catalog `rules:` gate checks), **`check`** (four meanings), and **`config item`**
  (a current-state record and a decision item, in one sentence at decisions.yaml L201).

## Sources and abbreviations

- **DD**: [docs/data-decisions.md](../data-decisions.md).
  **DY**: [reference/decisions.yaml](../../reference/decisions.yaml).
  **G**: [GLOSSARY.md](../../GLOSSARY.md).
  **PG**: [docs/data-phase-gate.md](../data-phase-gate.md).
  **TS**: [docs/data-target-state.md](../data-target-state.md).
  **FP**: [docs/flow-planning.md](../flow-planning.md).
  **LM**: [docs/specs/lineage-map-spec.md](../specs/lineage-map-spec.md).
  **RC**: [reference/readiness-checks.yaml](../../reference/readiness-checks.yaml).
  **DR**: [docs/data-readiness.md](../data-readiness.md).
  **M**: [tools/rp-schema/rp_schema/models/decisions.py](../../tools/rp-schema/rp_schema/models/decisions.py).
  **H**: `planning-dag-review-handoff.md` (repo root, untracked).
- External sources were fetched on 2026-11-20.
  The OMG DMN 1.3 and BPMN 2.0.2 PDFs and Evans' DDD Reference were downloaded and read as text.
  The DMN 1.5 PDF exceeded the fetch size limit, so DMN citations are to 1.3.

## The six senses, as found

| # | Sense | Examples |
| --- | --- | --- |
| 1 | A catalog entry: `id`, `question`, `trigger`, `schema`, `suggestion`, `sections`, `rules` | DY L1 "One entry per decision", DY L35-61; DD L73 "Every decision is defined in reference/decisions.yaml"; ADR 0005 L17 "its changed catalog entry" |
| 2 | One catalog entry applied to one TLA: one file, one ticket, one plan node | DD L11 "one decision per file and one ticket per decision"; M L194 `DecisionFile` "One decision: a ticket-sized file"; DD L67 "A decision is made when..."; PG L11 "A decision passes when..."; H L14-16 |
| 3 | One item inside it, with derived status `open`/`decided`/`stale`/`obsolete` | DD L50-59; M L48 `DecisionItem`; ADR 0017 L27 and FP L37 "Each open decision item is a human task node" (H L15 says this is wrong) |
| 4 | The human's recorded answer: an entry of the `decisions` map, next to `suggestions` | DD L31-46; M L204; DD L57-59 status table rows say "A decision whose `fingerprint`..."; TS L357 "`pending_decision` until that decision is `decided`"; data-conventions.md L9 "when the decision is that the repository doesn't exist" |
| 5 | The decision agent, which writes suggestions and `target_state.yaml` and never writes answers | DD L5, DD L42; flow-shared-context.md L36; TS L3 |
| 6 | The Origin kind `Decision`, written `{decision: <decision>.<item_field>}` | LM L30, L60, L88; G L36 "a named decision item" |

Derived uses: the sentinel `pending_decision` waits on an item that is `open` or `stale`
(data-conventions.md L7);
a `decided:` condition means an item "is decided (not open, not stale) with that value"
(DY L8-9); a "decision task" is one task per catalog entry (H L14, H L104).

Observations:

- Sense 6 addresses the **definition**
  (sense 1 id plus a field of the item schema),
  not a TLA's file: LM L30 says "A decision and item in `reference/decisions.yaml`".
  The Task Origin does the same with task ids (ADR 0016 L16).
  So Origin kinds already name definitions.
- "Made" and "passes" differ.
  "Made" is every non-`obsolete` item `decided` (DD L67).
  "Passes" adds schema validation and the catalog `rules` (PG L11).
  Discovery complete uses "made" (PG L31).
- The same word inside the catalog is itself split: the catalog `suggestion:` field is **how** to compute a suggestion
  (DY L14),
  while a suggestion in a file is **one proposed answer**
  (DD L42). flow-discovery.md L110 calls the former "suggestion definitions".

## A. Prior art

### FHIR Questionnaire and QuestionnaireResponse (closest analogue)

Source: [hl7.org/fhir/questionnaire.html](https://hl7.org/fhir/questionnaire.html),
[hl7.org/fhir/questionnaireresponse.html](https://hl7.org/fhir/questionnaireresponse.html),
[hl7.org/fhir/definition.html](https://hl7.org/fhir/definition.html).

- **Definition**: a Questionnaire is a structured set of questions for collecting answers.
  It is "subject and time-independent", while a response is about one specific subject.
- **Sub-question**: an `item` is a question, a group of questions, or display text, and items nest.
- **Stable address**: `linkId` is unique within the Questionnaire and ties each response item to its questionnaire item.
- **Instance**: a QuestionnaireResponse has a required `questionnaire` reference to the definition it answers,
  an optional `subject` (who the answers are about), and a required `status`
  (in-progress, completed, amended, entered-in-error, stopped).
- **Answer**: each response `item` holds `answer` entries, each with one `value[x]`.
- **Conditions and defaults**: `enableWhen` shows an item only when another answer meets a condition.
  `answerOption` lists permitted answers.
  `initial` pre-fills a value.
- **The Definition pattern**: FHIR groups Questionnaire,
  ActivityDefinition and PlanDefinition as "definition" resources.
  They are independent of any subject or timeframe, and Request and Event resources instantiate them.

Mapping: catalog entry = Questionnaire, decision file = QuestionnaireResponse with `subject` = the TLA,
decision item = item, item id = `linkId`, `trigger.when` = `enableWhen`, schema `enum` = `answerOption`,
suggestion ≈ `initial` (a pre-filled value; FHIR has no separate proposal map).

Difference: in FHIR one definition item maps to at most one response item.
Here `for_each` fans one catalog entry out to many items (DY L7), so item ids are templates
(DY L12), not fixed `linkId`s.

### OMG DMN (Decision Model and Notation)

Source: [DMN 1.3 PDF](https://www.omg.org/spec/DMN/1.3/PDF), clauses 5.3.1, 6.3.7, 7.1, 8.

- DMN notes that "decision" means either the act of choosing or the option chosen, and adopts the **act** (5.3.1).
  A Decision element determines an output from inputs using decision logic.
- **Input Data** is information used as input by Decisions.
  A **Decision Requirements Graph (DRG)** connects decisions through information, knowledge and authority requirements
  (5.3.1, 6).
- A Decision has optional `question` and `allowedAnswers` attributes;
  the output of the Decision is the answer to the question (6.3.7).
- A **decision table** is a tabular form of decision logic.
  Each **rule** is one row of input and output entries (7.1, 8).
- DMN's Decision is a **definition** that is evaluated many times.
  There is no DMN name for one evaluation's record.

Relevance: DMN's `question` matches the catalog's `question` field.
Its DRG matches the `decided:` dependencies between catalog entries (DY L118-119, L234, L262-264).
Its "rule" (a table row) is a third meaning of rule next to the glossary Rule and catalog `rules:`.

### OMG BPMN

Source: [BPMN 2.0.2 PDF](https://www.omg.org/spec/BPMN/2.0.2/PDF), clauses 7 (Table 7.2), 10.3.3, 10.6, 10.9, 13.4.

- A **Task** is an atomic Activity within a Process (Table 7.2, 10.3.3).
  A **User Task** is work a human performer does with a runtime's help (10.3.3).
- A **Gateway** controls how sequence flows converge and diverge (10.6).
  The Exclusive Gateway is also titled "Exclusive Decision (data-based)" (13.4.2).
  So in BPMN a "decision" is a branch point in a flow.
- A **Process** is the definition.
  A **Process instance** has runtime attributes available only during execution (10.9, Table 10.2).
- A **Business Rule Task** sends input to a rules engine and gets its output (10.3.3).

Relevance: a human decision in this repo is a BPMN User Task, not a Gateway.
The branch it causes ("`replace` and `retire` plan different work", ADR 0017 L27) is the Gateway.
This supports rejecting "decision point" for the catalog entry.

### ADR and MADR

Sources:
[Nygard, "Documenting Architecture Decisions"](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions),
[adr.github.io](https://adr.github.io/), [MADR](https://adr.github.io/madr/).

- Nygard: an ADR is a short file recording one significant decision, with title, context, decision,
  status and consequences.
  Status is proposed, accepted, deprecated or superseded.
  Records are numbered and never deleted; a reversed one is marked superseded.
- adr.github.io separates the **Architectural Decision** (the choice), the **ADR**
  (the document recording one), and the **decision log** (all ADRs).
  It does not name an open question that is still to be decided.
- MADR's sections include "Considered Options" and "Decision Outcome" with a "Chosen option".
  Status adds `rejected`.

Relevance: ADR practice splits the choice from its **record**.
The repo does too: the Git commit is the decision, not the ticket (DD L67), and the file is the record.
MADR's "considered options" ≈ the schema `enum`; "chosen option" ≈ the answer.
"Superseded, never deleted" matches the `obsolete` status (DD L59) and "the plan never forgets" (ADR 0017 L29).
The repo's own ADRs use these status words (`docs/adr/0001-*.md` L2).

### JSON Schema and OpenAPI

Sources: [JSON Schema 2020-12 Core](https://json-schema.org/draft/2020-12/json-schema-core),
[OpenAPI 3.1.0](https://spec.openapis.org/oas/v3.1.0).

- JSON Schema 4.2: a document a schema is applied to is an **instance**.
  4.3: a **schema** describes an instance.
  7: **assertions** validate and give a boolean; **annotations** attach information without affecting the result.
- OpenAPI says models "are defined using the Schema Object" (4.4) and does not use "instance" in the parts read.

Relevance: each catalog entry already contains a `schema:` in JSON Schema 2020-12
(DD L76), so "schema" and "type" are taken inside the entry.
JSON Schema's `type` keyword appears in every entry (for example DY L213 `type: object`).

### DDD ubiquitous language

Sources:
[Evans, DDD Reference (2015)](https://www.domainlanguage.com/wp-content/uploads/2016/05/DDD_Reference_2015-03.pdf) pp.
3-4, [Fowler, UbiquitousLanguage](https://martinfowler.com/bliki/UbiquitousLanguage.html),
[Fowler, BoundedContext](https://martinfowler.com/bliki/BoundedContext.html).

- Evans: use the same language in diagrams, writing, speech and code within a bounded context.
  "A change in the language is a change to the model", followed by renaming classes, methods and modules (p. 3).
- Fowler: the language must be rigorous because software does not cope with ambiguity,
  and developers should watch for ambiguous or conflicting terms.
  Polysemes such as "meter" can be smoothed over in conversation but not in software.
  Bounded contexts are the remedy across contexts.

Relevance: the repo is one bounded context
(`docs/agents/domain.md`, CLAUDE.md "Single-context"), so overloads cannot be resolved by context boundaries.
They must be split into distinct terms, and renames reach the models (`DecisionItem`, `DecisionFile`) and file keys.

### schema.org Question and Answer

Source: [schema.org/Question](https://schema.org/Question).

- `suggestedAnswer`: a possible answer, one of several, which may be wrong.
- `acceptedAnswer`: the answer chosen as best, by votes or the question's author.

Relevance: a direct precedent for `suggestions` / `decisions`.
It names both sides as kinds of **answer**.

### Summary of the split

| Role | FHIR | DMN | BPMN | ADR | JSON Schema | schema.org | This repo today |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Definition | Questionnaire (a "definition" resource) | Decision | Process / Task | (template) | schema | Question | catalog entry (sense 1) |
| Per-subject instance | QuestionnaireResponse (`subject`) | (none) | Process instance | ADR | instance | (none) | decision file (sense 2) |
| Sub-question | item | (none) | (none) | (none) | property | (none) | decision item (sense 3) |
| Stable address | linkId | id | id | number | JSON Pointer | (none) | item id (DD L13) |
| Proposal | `initial` (weak) | (none) | (none) | status `proposed` | (none) | suggestedAnswer | suggestion |
| Human's answer | answer | output | (none) | "Decision" / chosen option | (none) | acceptedAnswer | `decisions` entry (sense 4) |
| Condition | enableWhen | information requirement | gateway condition | (none) | `if`/`then` | (none) | `trigger.when` |

## B. Mapping table

Collision checks are against G, item ids in DY, and a `git grep -w` over `GLOSSARY.md`, `docs/*.md`, `docs/adr`,
`docs/specs`, `reference`, `investigation` and the models (research and proposal notes excluded).

| # | Sense | Candidate | Prior art | Pros here | Cons and collisions here |
| --- | --- | --- | --- | --- | --- |
| 1 | Catalog entry | **Decision type** | OO type/instance; none of the sources above | Short; reads naturally ("the `config` decision type"); "type" vs instance is unambiguous for engineers; zero current uses of "decision type" | G L41 lists "Task type" under _Avoid_ for the task equivalent, so the two catalogs would name their entries differently. "Type" is already JSON Schema's `type:` in every entry (DY L213) and Pydantic "real type" (ADR 0014; LM L7). "File type" means versioned file kind (ADR 0009 L20, ADR 0016 L14). |
| 1 | | **Decision definition** | FHIR Definition pattern; flow-discovery.md L110 "suggestion definitions" | Matches the closest analogue; DD L73 already says "Every decision is defined in" the catalog | G L68 defines Rule as "a definition in a `reference/` data file", so "definition" is Rule's genus word; longer |
| 1 | | **Catalog entry** / **decision entry** | (generic) | Already in use: ADR 0005 L17, L19; LM L115; DR L15 for readiness checks | Generic; says nothing about type vs instance; "entry" is also an Origin entry (`x-origin` entries, ADR 0013) |
| 1 | | **Decision point** | BPMN gateway is a flow branch (13.4.2) | | Rejected with the user: reads as a node in a flow, that is the instance |
| 1 | | **Potential decision** | | | Rejected with the user: reads as a lifecycle status |
| 1 | | **Question** | DMN `question` (6.3.7), FHIR Questionnaire | Every entry has a `question:` field (DY L4) | Collides with `open_questions_url` (data-tla-info.md L41; DD L7 distinguishes them on purpose), "opens a question for a human" (DD L61), and the readiness catalog's own `question:` (DR L18) |
| 2 | Per-TLA instance | **Decision** (agreed) | ADR "decision" (the choice); DMN uses it for the definition | One file, one ticket, one node (DD L11, H L14) | DMN and BPMN use the word for other things, so the glossary must define it. DD and the models also use it for senses 3 and 4 today (see the six-senses table). |
| 2 | | Decision file / decision record | ADR = "record" | Names the artifact precisely | The file is the record; the Decision is the thing recorded, and the commit is the act (DD L67) |
| 2 | | Response | FHIR QuestionnaireResponse | Strong analogue | Only generic HTTP uses in the repo (investigation/capability-security.md L37); but "decision response" reads awkwardly beside "Decision" |
| 3 | Item | **Decision item** (keep) | FHIR `item` | Already the model name (M L48), ADR 0005 L17, ADR 0017 L27; status table is "Item status" (DD L50) | "Item" also means a current-state config item (data-current-state.md L67), a list item in path syntax (ADR 0014 L9), and the `item` field of a contract setting (TS L292). See C. |
| 3 | | Question / sub-question | FHIR item text | | Same collisions as "question" above |
| 4 | Human's answer | **Answer** | FHIR `answer`, schema.org `acceptedAnswer`, DMN "answer to the question" | Frees "decision(s)" from sense 4; pairs with suggestion (schema.org); 14 incidental uses, none a defined term (for example DD L45 "the suggestion it answers") | Renaming the `decisions` map key to `answers` is a breaking change needing a schema version bump and migration (G L19-20; ADR 0009). The prose term can come first. |
| 4 | | Ruling / choice / outcome | MADR "Decision Outcome", "Chosen option" | "Outcome" is used for capability outcomes already | "Outcome" collides with capability outcomes (ADR 0017 L15 "a capability outcome's `transformations`"). "Choice" is used loosely (DD L5). |
| 4 | | Response | FHIR | | Better reserved for sense 2 if used at all |
| 5 | Decision agent | Suggestion agent | (none) | Says it only suggests | Too narrow: it also writes `target_state.yaml` (TS L3) and runs the planner (flow-shared-context.md L38) |
| 5 | | **Target-state agent** | (none) | Names its main output; mirrors "extraction agent" naming by product | It also writes suggestions inside decision files (flow-shared-context.md L36) |
| 5 | | Keep "decision agent" | | No churn | Keeps the most misleading sense alive: it "never writes to `decisions`" (DD L42) |
| 6 | Origin kind | **Decision** (keep) | | Parallel to Task, which also names a definition id (ADR 0016 L16); kind names are capitalized and contextual | The address is `<decision type id>.<item field>`; LM L30 and L60 should say "decision type" (or the chosen sense-1 term) and "item field" |
| - | `pending_decision` | keep | | A sentinel rename is a breaking change (ADR 0006, ADR 0009) | Strictly it waits on an item's answer (data-conventions.md L7). Acceptable: the item belongs to a Decision. |
| - | `decided:` condition | keep | | Item-level, matches status `decided` (DD L57) | |
| - | Decision task | keep | ADR 0017; BPMN User Task | One task per sense-1 entry (H L14); node = Decision | Sense-1 term choice decides whether its task id equals the decision type id (H L54) |

## C. Other overloaded terms

Only terms with genuinely distinct senses.
Each sense has at least one citation.

### `stale`, `obsolete`, `open`, `done` and `status` (worst)

Three status vocabularies share words, and the same word has different conditions:

| Word | Decision item (derived from two maps) | Plan node | Ticket | Other |
| --- | --- | --- | --- | --- |
| `stale` | Answer fingerprint ≠ suggestion fingerprint (DD L58) | Fingerprints changed while its ticket is open (FP L80) | Recorded section fingerprints no longer match (flow-transformation.md L17, L38) | "stale patch" in the Lineage map tool (`tools/rp-schema/rp_schema/lineage_apply.py` L151) |
| `obsolete` | Answer with no suggestion, trigger no longer fires (DD L59) | Trigger no longer holds (FP L83) | Transformation no longer required (flow-transformation.md L40) | |
| `open` | Suggestion with no answer (DD L56) | (not a node status) | Ticket state "open" (flow-transformation.md L38) | Open question (`open_questions_url`, PG L33) |
| `done` | | Ticket closed and check done (FP L81) | | Readiness result status (DR L82) |

Other `status` fields: readiness result `status`
(DR L82: `unknown`, `not_needed`, `not_started`, `requested`, `done`);
target capability `status` that is really the answer's `disposition` (TS L282); ADR front matter
(`docs/adr/0001-*.md` L2).
Also, ADR 0006 L14 calls `open` "the existing item `status` value", while DD L52 says status "is never stored".

### `section`

1. A target-state slice: one per part, environment and repository, with a fingerprint (TS L130).
2. The catalog `sections:` field, described as "the target_state sections the decision feeds"
   (DY L16),
   but its values are field paths, not sections in sense 1: `[capabilities, retired_config]`
   (DY L226), `[authorization.claims, ...]` (DY L253), `[application_repos.<repository>.will_migrate, ...]` (DY L59).
3. Gate granularity: PG L3 reports "per `target_state` section", PG L7 evaluates "per part and environment".

### `part`

1. Infrastructure or application part of the target state (TS L138-143).
2. Gate and completion scope (PG L7, "A part's result is its completion record").
   ADR 0017 L21 removes parts as an ordering source, but TS L130 still derives sections from parts.
   Not a polyseme in itself, but the boundary with "section" is blurred (TS L130: "A section follows the parts").

### `rule`

1. Glossary **Rule**: a `reference/` data definition that computes a target value, an Origin kind
   (G L67-68; ADR 0013 L15).
2. Catalog `rules:` entries: prose `check:` lines the phase gate runs (DD L79; DY L20, L61).
   These are checks, not Rules.
3. Gate logic in general: "Rules that need `will_migrate`... read them from `decisions`"
   (PG L3); "Each rule does the same for the values it reads" (PG L38).
4. Current-state authorization rules (OES policy) (data-current-state.md L402-417).
5. Generic: "the rule that every current-state item needs a suggestion" (DD L63); "`rp-schema check` rules"
   (data-deferred.md L11).
6. Prior art adds DMN's decision-table rule (DMN 1.3 clause 8).
H L105 already flags ADR 0017 L12 "Rule-style reference file" as a misuse.

### `check`

1. Readiness check: a catalog entry (DR L15) and also its per-TLA result ("A check passes", PG L18).
   This is the same definition/instance overload as "decision".
2. Catalog `check:` lines under `rules:` (DY L61, L199-201).
3. The `rp-schema check` CLI (LM L53; ADR 0015 L25).
4. Named sub-checks: "Lineage map check" (LM L53), "Catalog check" (LM L122).

### `trigger`

1. Decision catalog trigger: an object with `for_each`, `when`, `item_id` (DY L6-13; DD L75).
2. Task trigger: `always`, `applies_when`, or a difference (ADR 0017 L15; FP L24).
3. `raised_by.trigger`: a string naming "the catalog trigger that fired", example `attribute_consumed` (M L18; DD L23).
   No catalog trigger has a name, so this string has nothing to resolve to.
4. Generic event sense: webhooks trigger agents
   (flow-communication.md L32); a readiness check "triggers" an investigation (TS L149).

### `item` and `config item`

1. Decision item (M L48; DD L11).
2. Current-state config item, a record in `config_items` (data-current-state.md L67, L261).
3. A `config` decision item: "any config item is decided key_vault_secret"
   (DY L412; reference/infrastructure-configurations.yaml L9).
4. A contract setting's `item` field, "the ID of the `new` config item" (TS L292).
5. `applies_when.item`, an item id pattern (DR L22; RC L96).
6. A list element in path syntax (`[*]`, ADR 0014 L9).
DY L201 uses senses 2 and 1 in one sentence: "Every current_state config item of a migrating repository has an item."

### `origin`

1. Glossary **Origin**, the source of a target field (G L35-37).
2. The `config` item field `origin: discovered | new` (DY L162; M L103).
3. `x-origin`, the model metadata holding sense 1 (ADR 0012).
4. The HTTP `Origin` header (investigation/capability-security.md L36).

### `capability` and `directory_lookup`

1. A capability id from `reference/capabilities.yaml` (G L71-73).
2. The `capability` decision type (DY L203), with items `capability.{capability}` (DY L208).
3. The target record `capabilities[*]` (TS L282) and current-state record (data-current-state.md L294).
   `directory_lookup` is both a capability id (reference/capabilities.yaml L32) and a decision type id (DY L257).
   So `capability.directory_lookup` (item) and `directory_lookup.{tla}` (item) are different decisions.
   DR L50 "when a `directory_lookup` item exists" relies on the reader knowing which.
   This is the case for the proposed `graph_access` and `capability_disposition` renames;
   neither id is used anywhere today (`git grep -w` returns 0).

### Decision type ids that equal target fields or section names

`authorization`, `infrastructure`, `deployment`, `runtime_profile`, `data_storage`,
`integrations` are both decision type ids and target-state fields (DY L289, L395, L456, L418, L544, L578; TS L112-126).
Two cause real problems:

- `infrastructure` items are `infrastructure.{configuration}`
  (DY L401), the same shape as section names `infrastructure.<environment>` (TS L130).
- `authorization` item ids are `authorization.{repository}.{slug}`
  (DY L296), while `authorization.external_user_identity` is a target path (DD L83).
  RC L187, L196 and L205 use `applies_when: {item: authorization.external_user_identity}`, and DR L50 repeats it,
  but no such item id exists: the item is `external_user_identity.{tla}` (DY L383).
  This is a dangling reference.
  The proposed `app_roles` and `infrastructure_configurations` ids have no current uses.
  `app_roles` sits close to the `app_role` disposition and field (DY L305-306).

The `ldap_attributes` decision's items use prefix `ldap.`
(DY L235), the only catalog entry whose item prefix differs from its id.
The Lineage map spec and `rp-schema check` address decisions by id
(LM L30),
while readiness `applies_when` addresses items by prefix
(DR L22), so the two addressing schemes disagree for this entry.

### `environment`

1. A current environment name, from `current_state.environments` (data-conventions.md L23).
2. A target environment name: "Every environment name in an item is a TARGET environment name"
   (DY L26),
   mapped through `environment_mapping`
   (TS L110).
   data-conventions.md L23 defines only sense 1, but every decision, task-result and plan key uses sense 2
   (ADR 0016 L9).

### `evidence`

1. Raw files under `evidence/` (ADR 0016 L33).
2. Ticket completion values in `evidence/tasks/<task_id>/` (ADR 0016 L15), which H L11 drops for planning.
3. The `pending_evidence` sentinel, which means a task result does not exist yet
   (ADR 0016 L17), and also deployed evidence missing (TS L454).
   G L65 lists "evidence" under _Avoid_ for Task result,
   yet the sentinel for a missing task result is `pending_evidence`.
   ADR 0016 L42 says deployed evidence moves to `task_results/infrastructure_deployed.yaml`,
   while TS L149 still names `evidence/deployed/<environment>.yaml`.

### `ticket`, `node` and task instance

G L48 defines Node as "one task instance in the plan"; G L60 defines Ticket as "one instance of a task id".
Two terms both claim "instance of a task".
H L101-102 already proposes "has at most one ticket" and "the ticketing-system record of one node".

### Terms checked and not reported

`fingerprint` has one mechanism (a hash of canonical JSON or YAML) applied to suggestions and sections
(DD L65, TS L132), so it is one sense with two subjects.
`catalog` consistently means a reference file of definitions;
the only issue is that bare "the catalog" depends on context
(PG L11 is the decision catalog, PG L23 the readiness catalog) and G L29 avoids "Catalog file".
`plan`, `requires`, `gate` and `task` are used consistently with the glossary apart from the issues listed above.
`node` is not used outside the plan.

## D. Recommendation

**All of this section is recommendation, not fact.**

### Decision family: proposed glossary block

```markdown
**Decision type**:
An entry in the decision catalog `reference/decisions.yaml`, such as `config` or `capability_disposition`: the question, the trigger that raises its items, the item schema, how to suggest an answer, and the gate checks. It is the same for every TLA.
_Avoid_: Decision point, potential decision, decision definition, question

**Decision**:
One decision type applied to one TLA: the file `data/<tla>/decisions/<decision type id>.json`, one node of that decision type's task, and at most one ticket. It is made when every item that is not `obsolete` is `decided`.
_Avoid_: Decision file (for the concept), decision instance

**Decision item**:
One question inside a Decision, keyed by a stable item id built from the decision type's `item_id` template, such as `config.reponame1.DB_URL`. Its status (`open`, `decided`, `stale`, `obsolete`) is derived from its suggestion and its answer.
_Avoid_: Item (alone, where config items are also in play), sub-decision

**Suggestion**:
The target-state agent's proposed answer for one decision item, with `raised_by`. Consumers never read it.
_Avoid_: Recommendation, default

**Answer**:
A human's recorded choice for one decision item, with `decided_by` and the `fingerprint` of the suggestion it answers. Consumers read only answers.
_Avoid_: Decision (for one item's value), response
```

Notes on this block:

- **Decision type vs decision definition.**
  "Decision type" is the user's working choice, and the term has no current collisions as a phrase.
  It conflicts with G L41, which avoids "Task type" for task ids.
  Either change G L41 so tasks also say "task type"
  (with "task id" as its id), or pick "decision definition", which matches FHIR's Definition pattern and DD L73.
  Recommend: keep **Decision type** and change G L41 in the same pass,
  so both catalogs say "type" and "id" the same way.
- **Answer** is a prose term first.
  Renaming the `decisions` map key to `answers` (and `DecisionFile.decisions` in M L204) is a breaking change
  (ADR 0009) and should be its own issue.
  Until then, the glossary entry can say "recorded in the `decisions` map".
- **Decision agent → target-state agent.** The agent never decides (DD L42).
  Rename in prose and diagrams (flow-shared-context.md L34-51).
  If the rename is not taken, the glossary should still say that it suggests and computes, and never answers.
- **Origin kind Decision** stays.
  Change LM L30, L60 and L88 to "a decision type and item field",
  and G L36 "a named decision item" to "a decision type's item field".
- **`pending_decision` and `decided:`** stay.
  Their definitions should say "an item that is `open` or `stale`" (already true in data-conventions.md L7).
- **One predicate.**
  Pick "made" or "passes" for a Decision (DD L67 vs PG L11), and use the other only for the gate.
- **The proposed id renames** (`directory_lookup` → `graph_access`, `capability` → `capability_disposition`,
  `ldap.` → `ldap_attributes.`, `authorization` → `app_roles`, `infrastructure` → `infrastructure_configurations`)
  remove the collisions found in C.
  Item ids are cited by `target_state` records
  (DD L13) and stored in decision files, so they change data and need a migration hop.
  The dangling `authorization.external_user_identity` references in RC
  and DR should be fixed whatever the rename outcome.

### Worst other overloads, in priority order

1. **`stale` / `obsolete` / `open` / `status`**: three status vocabularies
   (item, node, ticket) share words with different conditions.
   Qualify every use ("item status", "node status") and give the glossary one entry per vocabulary,
   or rename the node's.
2. **`section`**: the catalog `sections:` field lists field paths, not sections.
   Rename the field (for example `feeds:`) or redefine it as sections.
3. **`rule` vs catalog `rules:`**: the catalog's `rules:` are gate checks.
   Rename the field to `checks:`, which also matches its `check:` lines.
4. **`check`**: readiness check (definition and result), catalog `check:` lines, and `rp-schema check`.
   Say "readiness check" and "check result" explicitly.
5. **`config item`**: means a current-state record and a `config` decision item (DY L201, L412).
   Use "config record" or "current-state config item" for the first.
6. **`origin` field on config items**: `origin: discovered | new` (DY L162) shadows the glossary Origin.
   Rename the field (G L37 already avoids "provenance" and "source" for Origin, so pick something like `found_in`).
7. **`trigger`**: two catalog trigger shapes plus `raised_by.trigger`, which names nothing.
   Define both in the glossary and fix `raised_by.trigger`.
8. **`environment`**: data-conventions.md L23 defines only current environments.
   Add "target environment" to the glossary.
9. **`evidence` vs `pending_evidence`**:
   the sentinel for a missing task result is named after the term the glossary avoids for task results.
10. **Node vs Ticket**: both are "a task instance" in G L48 and L60 (H L101-102 already proposes the fix).

Follow-up suggestions (not done here): a ticket for the dangling `authorization.external_user_identity` references;
a ticket for the `raised_by.trigger` shape;
and a check in `rp-schema check` that every readiness `applies_when.item` pattern matches some catalog `item_id`
template.
