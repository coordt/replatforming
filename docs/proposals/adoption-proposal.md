# Adoption proposal: one shared way to replatform

This proposal explains how the approach in the [executive brief](exec-brief.md) would work in practice.
It is written for the people deciding whether to adopt it.
Engineers who build and run it will find the detail in the another set of documents available on request.

## The problem

Moving an application from on-prem to Azure means gathering a lot of facts about it, making many choices,
and then carrying out the changes.
Several teams are doing this at the same time, each in its own way.
Our understanding of what replatforming involves is still changing.
When one team learns something, the others do not hear about it,
so they find the same problem again and may solve it differently.
Billing depends on completing set amounts of work, so every repeated discovery delays billing.

We want teams to work in parallel and also share what they learn.
Ariad's workflows can run in parallel but share no context.
Its workspaces share context but can be managed by only one person.
Neither alone gives us both.

## The idea: one shared record

We keep everything the teams learn in a single Git repository, and Ariad coordinates the people and agents who use it.
The repository holds the evidence gathered about each application, the structured facts extracted from it,
the decisions made, the reference material and rules, the instructions for agents,
and the small tools that do deterministic work.
Because it is Git, every change is versioned and attributed, and anyone can see what changed and when.

Two agents keep the record tidy.
One reads new evidence and extracts structured facts from it.
The other manages decisions and works out the target design.
Both run automatically when the record changes.

## One application's journey

An application moves through three phases.
Each builds on the record and adds to it.

### Discovery

We start by collecting evidence about the application as it is today: its design document,
its entry in the customer's configuration database, the permit to build, its configuration keys,
and the results of automated investigations of its code.
The extraction agent turns this into structured facts about the application and what parts of it are already done.

From those facts, the target-state agent proposes a target design on Azure.
Some choices need a person, so the agent suggests an answer and a human makes the final call.
Each decision updates the target design and may open the next one, so the design settles step by step.
Parts of an application can move ahead while other decisions remain open.
Discovery is finished when every decision is made and nothing in the target design is unknown.

**An example.**
The application has a configuration key that looks like it holds a password.
Discovery records the key and the code that reads it.
The target-state agent suggests that the key be treated as a secret and kept in Azure Key Vault.
A BSC team member reviews the suggestion and confirms it.
That choice is saved in the repository, with the person's name.
The target design now names exactly where this key will live.

### Planning

Ariad compares today's state to the target design and works out what must change.
It orders the work: infrastructure before the application that needs it, one environment before the next,
and anything that must exist before what uses it.
It then creates a ticket for each piece of work in the customer's own ticketing system.
A ticket is created only once the part of the design it depends on is settled.

In our example, one ticket says to create the Key Vault secret, and another says to deploy the application using it.
The second waits for the first.

### Transformation

People and agents complete the tickets.
A ticket becomes available the moment everything it depends on is done.
A transformation applies the target design but never changes it.
If someone discovers a missed need while working, they record it as new evidence and flag it,
and the decision process takes it from there.

If the design changes after a ticket was created, the affected tickets are flagged.
An open ticket is paused, a finished one gets a follow-up, and one no longer needed is marked obsolete.
This is how new learning reaches work already in progress without a meeting.
At the end we verify that the target design was reached.

In our example, the secret is created and the application is deployed using it.
The ticket is updated with the results, and the verification step confirms the design was met.

## How people and agents work together and stay visible

Several groups need a view of the effort: BSC engineers, BSC delivery owners, the customer's Application Teams,
and the customer's project managers.
Delivery owners and project managers need to see what is done and what is left without asking.

We use the customer's existing ticketing system for this, because it already handles assigning work,
recording proof of work, and showing status.
It varies by customer, but we need only that it supports dependencies and webhooks.
GitHub Issues is the fallback.
People and agents work from the same tickets.
When an agent needs a person, it opens a ticket and waits.
When the person closes it, the agent carries on.
Changes to the repository trigger the agents, and the agents' results come back as tickets.

## Working together on common problems

The record helps only if every team uses it and adds to it.
It is where we share and update solutions to problems, the documentation,
and our understanding of what replatforming involves.
Each team improves the process by adding what it learns, and nobody keeps a fix in a private document.
Without this, we keep repeating each other's mistakes.

- **Contribute freely.**
  Contributions land immediately, so no one waits for approval to share something.
- **Reconcile together.**
  A short standing cross-team forum, about weekly,
  surfaces common problems and settles where teams have taken different approaches.
- **Leadership expectation.**
  Teams are expected to draw from the shared record before solving a problem, and to contribute back what they learn.

## What the approach should give us

Teams work in parallel from the same record, so they stop repeating each other's work.
New findings reach the plan faster.
Tickets become available the moment their dependencies close, so there is less idle time.
A problem solved once is reused by every team.
Together these should bring billable milestones sooner.

## What is still open

We want to be plain about what is not yet built or proven.

- The capability rules, the catalog of decisions, and the tools that do the deterministic work still need to be written.
- The full method for planning and ordering work is deferred.
  See [deferred items](../data-deferred.md).
- The approach depends on agent judgment and on each customer's ticketing system behaving consistently.
  Neither is proven at scale.
- The benefit figures are still to be measured or set.

## What we are asking

Adopt the shared record as the single place teams record what they learn and decide,
run the applications through the three phases above,
and expect all teams to take part in the cross-team forum and contribute back.
