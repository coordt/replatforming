# Observable communication

## Parties involved

- BSC engineers: do the work and write the skills and automation.
- BSC delivery owners: manage delivery and need to see what is done and what is left.
- Application Team: the customer team that owns the application.
- Customer project managers: need to see the status of the effort.
- Ariad: requires a method for others to communicate with it, and it needs to communicate its progress and feedback. Webhooks and tickets can trigger Ariad, and tickets carry its status updates.

## Requirements

- BSC delivery owners and customer project managers can see the status of what is done and what is left to do across multiple workflows and tasks that need both human and agent completion.
- Humans and agents can both record what work was completed.
- Humans and agents can both do work in the same flow.
- Ariad can trigger a workflow when work is available.

## Two-pronged approach

Git webhooks and the customer's ticketing system

- The customer's ticketing system provides a common method for scheduling work, providing proof of work, assigning work, and providing visibility into the status of a replatforming effort. It varies by customer but always supports dependencies and webhooks. GitHub Issues is the fallback.
- Git webhooks trigger the [shared context agents](flow-shared-context.md#shared-context-agents), which determine whether the changes require tickets that trigger workflows.
