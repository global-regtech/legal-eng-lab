"""Phase 1 capstone models: the contract between legal text and code."""

from datetime import date
from typing import Annotated, Literal, cast

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, model_validator

STRICT = ConfigDict(strict=True, extra="forbid", frozen=True)

Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Actor = Literal["controller", "processor", "data_subject", "supervisory_authority", "member_state"]
Modality = Literal["obligation", "prohibition", "permission"]


class SourceDoc(BaseModel):
    """Which exact text was read, and how it was turned into the text offsets refer to."""

    model_config = STRICT

    eli: str = Field(pattern=r"^eli/reg/\d{4}/\d+/oj$")
    version_date: date
    source_url: str = Field(pattern=r"^https://eur-lex\.europa\.eu/")
    retrieved_on: date
    raw_sha256: Sha256
    text_sha256: Sha256
    normalization: Literal["html-text:v1+NFC+ws-collapse:v1"]
    char_count: int = Field(gt=0)


class Provision(BaseModel):
    """A citable unit, e.g. Art. 5(1)(a)."""

    model_config = STRICT

    article: int = Field(ge=1, le=99)
    paragraph: int | None = Field(default=None, ge=1)
    point: str | None = Field(default=None, pattern=r"^[a-z]$")

    @model_validator(mode="after")
    def point_needs_paragraph(self) -> "Provision":
        if self.point is not None and self.paragraph is None:
            raise ValueError("a point needs a paragraph: Art. 5(a) is not a citation, 5(1)(a) is")
        return self


class SourceSpan(BaseModel):
    """A verbatim quote and where it sits in the normalized source text."""

    model_config = STRICT

    start: int = Field(ge=0)
    end: int = Field(ge=1)
    quote: str = Field(min_length=1)

    @model_validator(mode="after")
    def check_against_source(self, info: ValidationInfo) -> "SourceSpan":
        if self.start >= self.end:
            raise ValueError(f"start ({self.start}) must be before end ({self.end})")
        if len(self.quote) != self.end - self.start:
            raise ValueError(
                f"quote is {len(self.quote)} characters but the span is {self.end - self.start}"
            )
        context = cast("dict[str, object] | None", info.context)
        source = context.get("source_text") if isinstance(context, dict) else None
        if source is None:
            raise ValueError("no source_text in validation context; refusing an unchecked span")
        if not isinstance(source, str):
            # Pydantic turns ValueError (not TypeError) into a ValidationError.
            raise ValueError("source_text in validation context must be a str")  # noqa: TRY004
        if self.end > len(source):
            raise ValueError(f"span {self.start}:{self.end} runs past the source ({len(source)})")
        actual = source[self.start : self.end]
        if actual != self.quote:
            raise ValueError(
                f"quote does not match the source at {self.start}:{self.end}\n"
                f"  record says: {self.quote!r}\n"
                f"  source has:  {actual!r}"
            )
        return self


class Obligation(BaseModel):
    """One deontic statement from the text: who must / must not / may do what."""

    model_config = STRICT

    id: str = Field(pattern=r"^art\d+-\d+(-[a-z])?-\d{2}$")
    provision: Provision
    actor: Actor
    modality: Modality
    action: str = Field(min_length=3)
    conditions: tuple[str, ...] = ()
    span: SourceSpan

    @model_validator(mode="after")
    def id_matches_provision(self) -> "Obligation":
        p = self.provision
        expected = f"art{p.article}-{p.paragraph}" + (f"-{p.point}" if p.point else "") + "-"
        if not self.id.startswith(expected):
            raise ValueError(f"id {self.id!r} does not match provision; expected {expected}NN")
        return self
