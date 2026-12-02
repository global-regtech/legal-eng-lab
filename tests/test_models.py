import json
from typing import Any

import pytest
from pydantic import ValidationError

from legal_eng_lab.models import Obligation, Provision, SourceDoc

SOURCE = (
    "1. Personal data shall be:\n"
    "(a) processed lawfully, fairly and in a transparent manner in relation to the data subject"
)
CTX = {"source_text": SOURCE}
QUOTE = "processed lawfully, fairly"
START = SOURCE.index(QUOTE)


def good_obligation() -> dict[str, Any]:
    return {
        "id": "art5-1-a-01",
        "provision": {"article": 5, "paragraph": 1, "point": "a"},
        "actor": "controller",
        "modality": "obligation",
        "action": "process personal data lawfully, fairly and transparently",
        "conditions": (),  # a tuple: strict mode rejects a Python list here
        "span": {"start": START, "end": START + len(QUOTE), "quote": QUOTE},
    }


def test_good_obligation_is_accepted() -> None:
    ob = Obligation.model_validate(good_obligation(), context=CTX)
    assert ob.provision.point == "a"


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        pytest.param("actor", "the business", "Input should be", id="unknown-actor"),
        pytest.param("modality", "duty", "Input should be", id="unknown-modality"),
        pytest.param("id", "art5-1-b-01", "does not match provision", id="id-wrong-point"),
        pytest.param("confidence", 0.9, "Extra inputs are not permitted", id="invented-field"),
    ],
)
def test_bad_obligation_is_rejected(field: str, value: object, message: str) -> None:
    data = good_obligation()
    data[field] = value
    with pytest.raises(ValidationError, match=message):
        Obligation.model_validate(data, context=CTX)


def test_point_without_paragraph_is_rejected() -> None:
    with pytest.raises(ValidationError, match="a point needs a paragraph"):
        Provision(article=5, point="a")


def test_source_doc_rejects_a_wrong_normalization_label() -> None:
    with pytest.raises(ValidationError, match="normalization"):
        SourceDoc.model_validate_json(
            '{"eli": "eli/reg/2016/679/oj", "version_date": "2016-05-04",'
            ' "source_url": "https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng",'
            ' "retrieved_on": "2026-11-30", "raw_sha256": "' + "a" * 64 + '",'
            ' "text_sha256": "' + "b" * 64 + '", "normalization": "NFC",'
            ' "char_count": 10}'
        )


def test_strict_tuple_python_list_vs_json_array() -> None:
    data = good_obligation() | {"conditions": ["in accordance with Article 89(1)"]}
    with pytest.raises(ValidationError, match="tuple"):
        Obligation.model_validate(data, context=CTX)  # a Python list is not a tuple
    ob = Obligation.model_validate_json(json.dumps(data), context=CTX)  # JSON arrays are fine
    assert ob.conditions == ("in accordance with Article 89(1)",)
