# Replatforming: adopt one shared way of working

## Topic

Teams moving applications from on-prem to Azure each work in their own way.
There is no shared understanding of the problem,
so every team discovers the same issues on its own and may solve them differently, or wrongly.

## Stakes

We can bill the customer only after certain amounts of work are complete.
Every hour spent rediscovering a known issue delays billing.

## Risks already showing

- Delivery is behind schedule.
- Teams working in isolation duplicate effort or contradict each other.
- Our understanding of replatforming is still evolving.
  Plans built on yesterday's understanding go stale as teams learn more.
- Without a shared place to learn, teams keep repeating each other's mistakes.
  What one team figures out stays with that team.

## Advice: adopt the approach

Keep everything the teams learn in one shared, versioned record,
and let Ariad coordinate the people and agents who use it.
Because our understanding is still changing, the point is not a finished playbook.
The point is one place where what several teams learn is consolidated,
so the whole effort can respond to new information quickly.

How an application moves through it:

1. **Discovery.**
   We gather evidence about the application as it is today,
   then settle the target design on Azure one decision at a time.
   Each decision updates the design and opens the next.
2. **Planning.**
   Ariad compares today's state to the target design, orders the work,
   and creates a ticket for each piece in the customer's ticketing system.
3. **Transformation.**
   People and agents complete the tickets.
   Each ticket starts as soon as what it depends on is done.
   At the end we verify that the target design was reached.

Delivery owners and customer project managers see status in the ticketing system they already use.

## Working together on common problems

The record only helps if every team uses it and adds to it.
It is where we share and update solutions to problems, the documentation,
and our understanding of what replatforming involves.
Each team improves the process by adding what it learns.
Nobody keeps a fix in a private document.

- **Contribute freely.**
  Contributions land right away, so no one waits on approval to share what they learned.
- **Reconcile together.**
  A short, standing cross-team forum (about weekly) surfaces common problems and settles
  where teams have taken different approaches.
- **Leadership expectation.**
  Teams are expected to draw from the shared record before solving a problem, and to contribute back what they learn.

## Benefits

- **Faster:** teams work in parallel from the same record instead of repeating each other's work.
- **Faster iteration:** when something new is learned,
  work already ticketed is flagged and follow-ups are created automatically, instead of waiting for a meeting.
- **Less idle time:** a ticket becomes available the moment its dependencies close.
- **One answer, not several:** a problem solved once is reused by every team.
- **Billing sooner:** earlier completion of billable milestones.

For the full narrative of how this would work, see the [adoption proposal](adoption-proposal.md).
