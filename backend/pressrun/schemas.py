from pydantic import BaseModel, Field, field_validator, model_validator

from .enums import Disposition, Machine, SealoutReason, Verdict


class Span(BaseModel):
    first_num: int = Field(ge=1, le=99999)
    last_num: int = Field(ge=1, le=99999)
    machine: Machine

    @model_validator(mode="after")
    def ordered_span(self):
        if not 0 <= self.last_num - self.first_num < 100:
            raise ValueError("一单顺序领取或封存 1 至 100 个编号。")
        return self


class MarkInput(BaseModel):
    mark_code: str = Field(pattern=r"^[A-Z0-9-]{3,24}$")
    ordinal_num: int = Field(ge=1, le=99999)
    machine: Machine
    pipe_alias: str = Field(min_length=2, max_length=30)
    glare_pct: float = Field(ge=0, le=100)
    confidence: float = Field(ge=0, le=1)
    offset_mm: float = Field(ge=0, le=10)
    missing_ticks: int = Field(ge=0, le=12)
    contrast: float = Field(ge=0, le=1)


class ClerkNote(BaseModel):
    note: str = Field(min_length=8, max_length=240)

    @field_validator("note", mode="before")
    @classmethod
    def strip_note(cls, value):
        return value.strip() if isinstance(value, str) else value


class ReviewInput(ClerkNote):
    decision: Verdict


class CloseoutInput(Span, ClerkNote):
    code: str = Field(pattern=r"^[A-Z0-9-]{3,24}$")
    disposition: Disposition
    reason: SealoutReason = SealoutReason.REGULAR

    @model_validator(mode="after")
    def wrong_roll_only_voids(self):
        if self.reason == SealoutReason.WRONG_ROLL and self.disposition != Disposition.VOID:
            raise ValueError("注明领错卷时只能封废，不能回收。")
        return self
