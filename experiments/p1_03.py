from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    ValidationInfo,
    field_validator,
    model_validator,
)

STRICT = ConfigDict(strict=True, extra="forbid", frozen=True)


def show(label, fn):
    try:
        print(label, "->", repr(fn()))
    except ValidationError as e:
        for err in e.errors():
            print(label, "-> REJECTED", err["loc"], "|", err["msg"])


class Citation(BaseModel):
    model_config = STRICT
    article: int = Field(ge=1, le=99)
    title: str

    @field_validator("title")
    @classmethod
    def title_is_trimmed(cls, value: str) -> str:
        if value != value.strip():
            raise ValueError("title has leading or trailing spaces")
        return value


show("1a", lambda: Citation(article=5, title="Principles"))
show("1b", lambda: Citation(article=5, title=" Principles"))


class Rule(BaseModel):
    model_config = STRICT
    modality: Literal["obligation", "prohibition", "permission"]
    has_exception: bool
    exception_text: str | None = None

    @model_validator(mode="after")
    def exception_needs_text(self) -> "Rule":
        if self.has_exception and self.exception_text is None:
            raise ValueError("has_exception=True but exception_text is missing")
        return self


show("2a", lambda: Rule(modality="prohibition", has_exception=True, exception_text="Art. 9(2)"))
show("2b", lambda: Rule(modality="prohibition", has_exception=True))


class Quote(BaseModel):
    model_config = STRICT
    text: str

    @model_validator(mode="after")
    def appears_in_source(self, info: ValidationInfo) -> "Quote":
        source = (info.context or {}).get("source_text")
        if source is None:
            raise ValueError("no source_text in validation context")
        if self.text not in source:
            raise ValueError(f"{self.text!r} does not appear in the source")
        return self


SRC = (
    "The controller shall be responsible for, and be able to demonstrate "
    "compliance with, paragraph 1"
)
show(
    "3a",
    lambda: Quote.model_validate({"text": "be able to demonstrate"}, context={"source_text": SRC}),
)
show("3b", lambda: Quote.model_validate({"text": "must demonstrate"}, context={"source_text": SRC}))
show("3c", lambda: Quote.model_validate({"text": "be able to demonstrate"}))
show("3d", lambda: Quote(text="be able to demonstrate"))


class Record(BaseModel):
    model_config = STRICT
    quote: Quote


show(
    "3e",
    lambda: Record.model_validate_json(
        '{"quote": {"text": "must demonstrate"}}', context={"source_text": SRC}
    ),
)


class Duty(BaseModel):
    model_config = STRICT
    kind: Literal["duty"]
    actor: Literal["controller", "processor"]
    action: str


class Definition(BaseModel):
    model_config = STRICT
    kind: Literal["definition"]
    term: str
    meaning: str


Content = Annotated[Duty | Definition, Field(discriminator="kind")]


class ProvisionContent(BaseModel):
    model_config = STRICT
    content: Content


show(
    "4a",
    lambda: ProvisionContent.model_validate_json(
        '{"content": {"kind": "definition", "term": "personal data", "meaning": "any information relating to an identified or identifiable natural person"}}'
    ),
)
show(
    "4b",
    lambda: ProvisionContent.model_validate_json(
        '{"content": {"kind": "duty", "actor": "controller"}}'
    ),
)
show(
    "4c",
    lambda: ProvisionContent.model_validate_json('{"content": {"kind": "recital", "text": "x"}}'),
)


class Untagged(BaseModel):
    content: Duty | Definition


try:
    Untagged.model_validate({"content": {"kind": "duty", "actor": "controller"}})
except ValidationError as e:
    print("4d untagged errors:", len(e.errors()))
