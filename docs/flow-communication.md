# Observable communication

A replatforming effort involves several groups that need to see the same status and hand work to one another.
This document describes who they are, what they need, and how the flow meets those needs.

## Parties involved

- **BSC engineers** do the work and write the skills and automation.
- **BSC delivery owners** manage delivery and need to see what is done and what is left.
- **The Application Team** is the customer team that owns the application.
- **Customer project managers** need to see the status of the effort.
- **Ariad** needs a way for others to communicate with it, and it needs to communicate its progress and take feedback.
  Webhooks and tickets can trigger Ariad, and tickets carry its status updates.

## Requirements

- BSC delivery owners and customer project managers can see what is done and what is left to do,
  across multiple workflows and tasks that need both human and agent completion.
- Humans and agents can both record what work was completed.
- Humans and agents can both do work in the same flow.
- Ariad can trigger a workflow when work is available.

> **TODO (diagram): communication channels.**
> Show the five parties (BSC engineers, BSC delivery owners, Application Team, customer project managers, Ariad) around
> the two channels.
> Git repository → Git webhooks → shared context agents → tickets; customer ticketing system
> (GitHub Issues as fallback)
> → webhooks → Ariad → workflows; Ariad posting status back to tickets;
> delivery owners and project managers reading status from the ticketing system.

## The two-pronged approach

The flow uses two channels: the customer's ticketing system, and Git webhooks.

### The customer's ticketing system

The ticketing system is the common method for scheduling work, assigning it, and providing proof that it was done.
It also gives everyone visibility into the status of the effort.
The system varies by customer, but it always supports dependencies and webhooks.
GitHub Issues is the fallback when a customer has none.

### Git webhooks

Git webhooks trigger the [shared context agents](flow-shared-context.md#the-shared-context-agents).
Those agents update the data files and the plan.
The orchestrator [creates tickets](flow-planning.md#creating-tickets) from the plan,
and the tickets in turn trigger workflows.
