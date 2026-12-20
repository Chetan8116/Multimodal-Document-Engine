from typing import Literal
from pydantic import BaseModel, Field
class Question(BaseModel):
    question: str = Field(min_length=1,max_length=2000)
class Evidence(BaseModel):
    page_number: int = Field(ge=1)
    content_type: Literal['text','table','chart','diagram','image','OCR text']
    content: str = Field(min_length=1)
    reference: str | None = None
    bounding_box: list[float] | None = None
class Operand(BaseModel):
    value: float
    unit: str = ''
    page_number: int = Field(ge=1)
    quote: str
class Calculation(BaseModel):
    operation: Literal['add','subtract','percent_change','ratio','average','min','max']
    operands: list[Operand] = Field(min_length=1,max_length=30)
class Draft(BaseModel):
    answer: str
    evidence: list[Evidence]
    evidence_status: Literal['sufficient','insufficient','ambiguous']
    calculation: Calculation | None = None
class Verdict(BaseModel):
    supported: bool
    reason: str
