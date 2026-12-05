import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from legal_eng_lab.rules import MissingFactError, Rule, evaluate, required_facts

ART6 = Path(__file__).parents[1] / "rules/art6_1.json"
FACTS = [
    "consent",
    "contract",
    "legal_obligation",
    "vital_interests",
    "public_task",
    "legitimate_interests",
    "interests_overridden",
    "public_authority_task",
]
NOTHING = dict.fromkeys(FACTS, False)


@pytest.fixture(scope="module")
def art6() -> Rule:
    return Rule.model_validate_json(ART6.read_text(encoding="utf-8"))


def test_required_facts_in_reading_order(art6: Rule) -> None:
    assert required_facts(art6.root) == FACTS


@pytest.mark.parametrize(
    ("true_facts", "lawful"),
    [
        pytest.param(set[str](), False, id="no-basis"),
        pytest.param({"consent"}, True, id="consent-6-1-a"),
        pytest.param({"legal_obligation"}, True, id="legal-obligation-6-1-c"),
        pytest.param({"legitimate_interests"}, True, id="legitimate-interests-6-1-f"),
        pytest.param({"legitimate_interests", "interests_overridden"}, False, id="li-overridden"),
        pytest.param(
            {"legitimate_interests", "public_authority_task"}, False, id="li-public-authority"
        ),
        pytest.param({"public_task", "public_authority_task"}, True, id="public-task-still-ok"),
        pytest.param({"contract", "public_authority_task"}, True, id="public-authority-contract"),
        pytest.param(
            {"consent", "legitimate_interests", "interests_overriden"},
            True,
            id="consent-rescues-overriden-li",
        ),
    ],
)
def test_art6_scenarios(art6: Rule, true_facts: set[str], lawful: bool) -> None:
    facts = NOTHING | dict.fromkeys(true_facts, True)
    assert evaluate(art6.root, facts) is lawful


def test_any_stops_at_the_first_true_basis(art6: Rule) -> None:
    # Only consent is known; the other facts are never asked for.
    assert evaluate(art6.root, {"consent": True}) is True


def test_missing_fact_is_named(art6: Rule) -> None:
    with pytest.raises(MissingFactError) as exc_info:
        evaluate(art6.root, {"consent": False})
    assert exc_info.value.args == ("contract",)


def test_round_trip(art6: Rule) -> None:
    assert Rule.model_validate_json(art6.model_dump_json()) == art6


A_FACT: dict[str, object] = {
    "kind": "fact",
    "name": "consent",
    "question": "Has the data subject given consent?",
    "cites": {"article": 6, "paragraph": 1, "point": "a"},
}
CITE = {"article": 6, "paragraph": 1}


@pytest.mark.parametrize(
    ("root", "error_type"),
    [
        pytest.param({**A_FACT, "kind": "maybe"}, "union_tag_invalid", id="unknown-node-kind"),
        pytest.param(
            {"kind": "all", "cites": CITE, "children": [A_FACT]}, "too_short", id="all-of-one"
        ),
        pytest.param(
            {"kind": "not", "cites": CITE, "children": [A_FACT, A_FACT]},
            "missing",
            id="not-with-children",
        ),
        pytest.param(
            {k: v for k, v in A_FACT.items() if k != "cites"}, "missing", id="no-citation"
        ),
        pytest.param({**A_FACT, "name": "Consent Given"}, "string_pattern_mismatch", id="bad-name"),
    ],
)
def test_malformed_tree_is_rejected(root: dict[str, object], error_type: str) -> None:
    with pytest.raises(ValidationError) as exc_info:
        Rule.model_validate_json(json.dumps({"name": "test_rule", "root": root}))
    assert error_type in {e["type"] for e in exc_info.value.errors()}


def test_deep_nesting_is_fine() -> None:
    node: dict[str, object] = A_FACT
    for _ in range(30):
        node = {"kind": "not", "cites": CITE, "child": node}
    rule = Rule.model_validate_json(json.dumps({"name": "deep", "root": node}))
    assert evaluate(rule.root, {"consent": True}) is True  # 30 NOTs: even count, unchanged
