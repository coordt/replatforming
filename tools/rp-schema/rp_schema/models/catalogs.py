"""Reference catalog models: `reference/tasks.yaml` and `reference/readiness-checks.yaml` (ADR 0023).

Reference files, not data files: kept out of `FILE_MODELS` and the schema export.
"""

from typing import Any, Literal, Self

from pydantic import Field, model_validator

from .base import Model, Opt

TaskScope = Literal["tla", "environment", "repository", "environment_repository"]
EdgeCondition = Literal["consumes_secret", "consumes_app_config_key", "moves_data_store"]
DEFAULT_RESPONSIBLE = "bsc_team"  # for a skill task or decision type that names no `responsible`


class CatalogMeta(Model):
    """The `meta` section of a reference catalog."""

    version: str = Field(description="Catalog version.", examples=["1.0"])


class HumanExecutor(Model):
    """A human task's owning role and how-to document."""

    role: str = Field(description="The role that owns the task's ticket.")
    instructions: str = Field(min_length=1, description="Path of the instructions document. Not checked to exist.")


class Executor(Model):
    """Who does the task: exactly one of `skill` or `human`."""

    skill: Opt[str] = Field(default=None, description="Path of the subskill that runs the task.")
    human: Opt[HumanExecutor] = Field(default=None, description="The owner and instructions of a human task.")

    @model_validator(mode="after")
    def _exactly_one(self) -> Self:
        if (self.skill is None) == (self.human is None):
            raise ValueError("needs exactly one of skill or human")
        return self


class AppliesWhen(Model):
    """A trigger on data: an item matching `item`, an ID pattern, and any other fields named."""

    applies_when: dict[str, Any] = Field(description="`{item: <pattern>, ...}`, the readiness `applies_when` shape.")

    @model_validator(mode="after")
    def _has_item(self) -> Self:
        if not isinstance(self.applies_when.get("item"), str):
            raise ValueError("applies_when needs an item pattern string")
        return self


class ConditionalRequire(Model):
    """A `requires` entry limited by an edge condition."""

    task: str = Field(description="The required task id.")
    when: EdgeCondition = Field(description="The edge condition that lets the required task have no node.")


class TransformationsRequire(Model):
    """A `requires` entry selecting every transformation that changes the application repository."""

    transformations: Literal["application"] = Field(
        description="The `changes_repository` value selected. A selected task whose trigger is false is left out."
    )

    def __str__(self) -> str:
        """The entry as `tasks.yaml` writes it."""
        return f"transformations: {self.transformations}"

    def select(self, tasks: dict[str, Task]) -> list[str]:
        """The selected task ids, in catalog order."""
        return [tid for tid, t in tasks.items() if t.changes_repository == self.transformations]


class PreviousEnvironmentRequire(Model):
    """A `requires` entry selecting tasks' nodes in the previous environment, for every migrating repository."""

    previous_environment: list[str] = Field(
        min_length=1,
        description="Task ids with an environment scope. One whose trigger is false is left out, "
        "and the first environment has no edge.",
    )

    def __str__(self) -> str:
        """The entry as `tasks.yaml` writes it."""
        return f"previous_environment: [{', '.join(self.previous_environment)}]"


class Task(Model):
    """One `tasks.yaml` entry."""

    scope: TaskScope = Field(description="What one node of the task covers.")
    group: str = Field(min_length=1, description="Its task group id: a display label, never a phase (ADR 0023).")
    executor: Executor = Field(description="A skill or a human role.")
    responsible: Opt[str] = Field(
        default=None,
        min_length=1,
        description="The role answerable for a skill task's ticket: it reviews, pushes and merges the agent's work. "
        f"`{DEFAULT_RESPONSIBLE}` when absent. Not allowed on a human task, whose role is answerable.",
    )
    duration_days: Any = Field(
        default=None,
        description="Elapsed working days from ready to done: a positive multiple of 0.5. "
        "Required, as `check_tasks` enforces; the planner ignores it.",
    )
    trigger: Literal["always", "capability_outcome"] | AppliesWhen = Field(
        description="What decides whether the task has a node."
    )
    requires: list[str | ConditionalRequire | TransformationsRequire | PreviousEnvironmentRequire] = Field(
        default_factory=list, description="Task ids it depends on, or a selector standing for several."
    )
    environments_in_order: bool = Field(default=False, description="Each environment's node waits on the previous.")
    changes_repository: Opt[Literal["application", "infrastructure"]] = Field(
        default=None, description="The repository a transformation changes; places it in a transformation chain."
    )
    reads: list[Literal["infrastructure", "application", "provisioned"]] = Field(
        default_factory=list, description="The layers whose slices its nodes read. None by default."
    )

    @model_validator(mode="after")
    def _unique_reads(self) -> Self:
        if len(set(self.reads)) != len(self.reads):
            raise ValueError("reads has a duplicate layer")
        return self

    @model_validator(mode="after")
    def _one_responsible_role(self) -> Self:
        if self.responsible and self.executor.human:
            raise ValueError("responsible is only for a skill task; a human task's role is responsible")
        return self

    @property
    def responsible_role(self) -> str:
        """The role answerable for the task's tickets."""
        return self.executor.human.role if self.executor.human else self.responsible or DEFAULT_RESPONSIBLE


class TaskCatalog(Model):
    """reference/tasks.yaml: every task id other than decision tasks."""

    meta: CatalogMeta
    groups: dict[str, str] = Field(description="Map of task group id to title, in display order.")
    tasks: dict[str, Task] = Field(description="Map of task id to task.")


class Discovery(Model):
    """How a readiness check finds its answer."""

    # `extraction`: `rp-schema extract` derives the result from files under data/<tla>/, with no lookup.
    performer: Literal["human", "agent", "extraction"]
    source: str
    lookup: str


class ReadinessCheck(Model):
    """One `readiness-checks.yaml` entry."""

    id: str
    question: str
    scope: TaskScope = Field(description="The scope of its task.")
    discovery: Discovery
    detail: Opt[dict[str, Any]] = None
    missing_finding: Opt[Literal["not_started"]] = Field(
        default=None,
        description="The result while there is no finding, for a check only its task's ticket can answer.",
    )
    first_environment: Opt[Literal["not_needed"]] = Field(
        default=None,
        description="The result in the first of several environments while there is no finding. "
        "Wins over `missing_finding` there.",
    )
    task: str = Field(description="The task whose node this check completes. Its trigger is the check's condition.")


class ReadinessCatalog(Model):
    """reference/readiness-checks.yaml: the readiness check catalog."""

    meta: CatalogMeta
    checks: list[ReadinessCheck]
