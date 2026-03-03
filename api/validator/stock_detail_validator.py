from datetime import datetime

from pydantic import BaseModel, Field, validator


class StockDetailRequest(BaseModel):
    stock_name: str = Field(..., example="AAPL")
    start_date: datetime = Field(default_factory=datetime.now, example="2024-03-20")
    end_date: datetime = Field(default=None, example="2024-03-21")

    @validator("end_date", pre=True, always=True)
    def set_end_date(cls, v, values):
        start_date = values.get("start_date", datetime.now())
        end_date = datetime.fromisoformat(v) if isinstance(v, str) else v

        if not end_date:
            return start_date
        if end_date < start_date:
            raise ValueError("end_date cannot be earlier than start_date")
        return end_date
