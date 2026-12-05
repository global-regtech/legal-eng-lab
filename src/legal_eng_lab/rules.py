"""P1.10: a rule tree. Statutes become nested All / Any / Not nodes over named facts.

Every node cites the provision it comes from, so any result can be traced back to the text.
"""

from collections.abc import Mapping
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from legal_eng_lab.models import STRICT, Provision


class Fact(BaseModel):
    """A yes/no question about the case, answered from outside the rule (by a person or a record)."""

    model_config = STRICT
    kind: Literal["fact"]
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    question: str = Field(min_length=10)
    cites: Provision


class All(BaseModel):
    """True only if every child is true (AND)."""

    model_config = STRICT
    kind: Literal["all"]
    cites: Provision
    children: tuple["Node", ...] = Field(min_length=2)


class Any(BaseModel):
    """True if at least one child is true (OR)."""

    model_config = STRICT
    kind: Literal["any"]
    cites: Provision
    children: tuple["Node", ...] = Field(min_length=2)


class Not(BaseModel):
    """True if its one child is false. Statutes say "except where", "unless", "shall not apply"."""

    model_config = STRICT
    kind: Literal["not"]
    cites: Provision
    child: "Node"


Node = Annotated[Fact | All | Any | Not, Field(discriminator="kind")]


class Rule(BaseModel):
    """A named rule: the top of one tree."""

    model_config = STRICT
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    root: Node


class MissingFactError(KeyError):
    """A fact the rule needs was not supplied. Phase 2 turns this into the answer `unknown`."""


def required_facts(node: Node) -> list[str]:
    """Every fact name the tree asks about, once each, in reading order."""
    match node:
        case Fact():
            return [node.name]
        case Not():
            return required_facts(node.child)
        case All() | Any():
            names: list[str] = []
            for child in node.children:
                names += [n for n in required_facts(child) if n not in names]
            return names


def evaluate(node: Node, facts: Mapping[str, bool]) -> bool:
    """Two-valued evaluation: True or False, or MissingFactError naming what is missing."""
    match node:
        case Fact():
            if node.name not in facts:
                raise MissingFactError(node.name)
            return facts[node.name]
        case Not():
            return not evaluate(node.child, facts)
        case All():
            return all(evaluate(child, facts) for child in node.children)
        case Any():
            return any(evaluate(child, facts) for child in node.children)
