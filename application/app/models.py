# app/models.py
from pydantic import BaseModel, Field
from typing import Optional, List, Dict
import datetime

class SyncRequest(BaseModel):
    spreadsheet_id: str

# Model for a single invoice, now including its source
class Invoice(BaseModel):
    invoice_id: str
    customer_name: str
    amount: float
    status: Optional[str] = None
    synced_at: datetime.datetime
    spreadsheet_id: str
    sheet_name: str

    class Config:
        from_attributes = True

# A new model to group invoices by their sheet
class SyncedSheet(BaseModel):
    sheet_name: str
    invoices: List[Invoice]

# The final result payload sent to the UI
class SyncResult(BaseModel):
    success: bool
    message: str
    synced_sheets: Dict[str, SyncedSheet] = Field(default_factory=dict)
    error: Optional[str] = None

