# Replatforming Flow

## Purpose

- Goal: move an application from an on-prem platform to Azure, using Ariad to orchestrate people and agents working together.
- End state: the application's target state has been reached and verified, and every ticket for the effort is closed with results recorded.

## Phases

- Discovery: gather evidence of the current state, then evolve the target state through decisions, section by section, until it settles
- Planning & orchestration: map the difference between the current and target state to transformations, order them, and create the tickets for them
- Transformation: carry out the transformations and verify the target state was reached

## Principles

- Coordinate only through data. Transformations never reference or call each other; they coordinate through `evidence/`, `decisions/`, `target_state.yaml`, and ticket relationships.
- Configuration is a concept separate from the configuration transformation. Capability rules declare the configuration they need, decisions bind it to concrete names and stores, and transformations only apply the result.
