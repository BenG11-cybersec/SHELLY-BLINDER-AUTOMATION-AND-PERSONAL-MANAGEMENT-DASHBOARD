from typing import Optional, Literal
from pydantic import BaseModel, Field, model_validator

class CoverCommand(BaseModel):
    action: Literal["open", "close", "stop"]
    position: Optional[int] = Field(default=None, ge=0, le=100)

class AlarmConfig(BaseModel):
    time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")  # csak érvényes HH:MM fogadható el
    message: str = ""
    days: str = "1,2,3,4,5,6,7"
    enabled: bool = True

HHMM_OPT = r"^(([01]\d|2[0-3]):[0-5]\d)?$"

class EventIn(BaseModel):
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    time: str = Field(default="", pattern=HHMM_OPT)
    end_time: str = Field(default="", pattern=HHMM_OPT)
    text: str = Field(min_length=1, max_length=120)
    place: str = Field(default="", max_length=80)
    note: str = Field(default="", max_length=400)

    @model_validator(mode="after")
    def end_after_start(self):
        if self.time and self.end_time and self.end_time <= self.time:
            raise ValueError("A befejezés a kezdés után legyen")
        return self

class BlindScheduleIn(BaseModel):
    time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    action: Literal["open", "close"]
    days: str = Field(default="1,2,3,4,5,6,7", pattern=r"^[1-7](,[1-7])*$")
