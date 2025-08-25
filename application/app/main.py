# app/main.py
from fastapi import FastAPI, Depends, HTTPException, Request, Response, Cookie
from fastapi.responses import RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from typing import Optional, Dict
import logging
from collections import defaultdict
from fastapi.middleware.cors import CORSMiddleware # Import CORS middleware

# Import local modules
from .services import database, encryption, google_auth
from .models import SyncRequest, SyncResult, Invoice, SyncedSheet

# --- App Setup ---
app = FastAPI(title="Google Sheets Sync Service")
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Add CORS middleware to allow the frontend to communicate with the backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)


app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

@app.on_event("startup")
def on_startup():
    database.create_db_and_tables()

# --- Helper Function ---
def get_synced_data(db: Session) -> Dict[str, SyncedSheet]:
    """Fetches all invoices and groups them by sheet name."""
    all_invoices = db.query(database.Invoice).order_by(database.Invoice.sheet_name, database.Invoice.invoice_id).all()
    
    synced_sheets = defaultdict(lambda: SyncedSheet(sheet_name="", invoices=[]))
    for invoice in all_invoices:
        sheet_name = invoice.sheet_name
        if not synced_sheets[sheet_name].sheet_name:
            synced_sheets[sheet_name].sheet_name = sheet_name
        synced_sheets[sheet_name].invoices.append(Invoice.from_orm(invoice))
        
    return dict(synced_sheets)

# --- Routes ---
@app.get("/")
def root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/auth/login")
def auth_login():
    flow = google_auth.get_google_auth_flow()
    authorization_url, state = flow.authorization_url(
        access_type='offline', prompt='consent'
    )
    return RedirectResponse(authorization_url)

@app.get("/auth/callback")
def auth_callback(request: Request, db: Session = Depends(database.get_db)):
    flow = google_auth.get_google_auth_flow()
    try:
        flow.fetch_token(authorization_response=str(request.url))
        credentials = flow.credentials
        
        user_info_service = google_auth.get_google_service(credentials, 'oauth2', 'v2')
        user_info = user_info_service.userinfo().get().execute()
        google_id = user_info['id']

        if credentials.refresh_token:
            encrypted_token = encryption.encrypt_token(credentials.refresh_token)
            user_data = {
                "google_id": google_id,
                "email": user_info['email'],
                "encrypted_refresh_token": encrypted_token
            }
            stmt = pg_insert(database.User).values(user_data)
            stmt = stmt.on_conflict_do_update(
                index_elements=['google_id'],
                set_={'email': stmt.excluded.email, 'encrypted_refresh_token': stmt.excluded.encrypted_refresh_token}
            )
            db.execute(stmt)
            db.commit()
            logger.info(f"Successfully stored/updated token for {user_info['email']}")
        
        response = RedirectResponse(url="/dashboard")
        response.set_cookie(key="user_session_id", value=google_id, httponly=True, max_age=86400)
        return response

    except Exception as e:
        logger.error(f"Error during OAuth callback: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Authentication failed: {e}")

@app.get("/dashboard")
def get_dashboard(request: Request, user_session_id: Optional[str] = Cookie(None), db: Session = Depends(database.get_db)):
    if not user_session_id:
        return RedirectResponse(url="/")
    
    user = db.query(database.User).filter(database.User.google_id == user_session_id).first()
    if not user:
        response = RedirectResponse(url="/")
        response.delete_cookie("user_session_id")
        return response

    synced_sheets = {}
    try:
        # Added a try...except block to gracefully handle DB connection errors
        synced_sheets = get_synced_data(db)
    except Exception as e:
        logger.error(f"Could not fetch initial data for dashboard: {e}")
        # If the DB fails, we can still render the page with an empty state.
        # The user can then attempt a sync.

    return templates.TemplateResponse("dashboard.html", {
        "request": request, 
        "user_email": user.email,
        "synced_sheets": synced_sheets
    })

@app.post("/sync", response_model=SyncResult)
def sync_data(
    sync_request: SyncRequest, 
    user_session_id: Optional[str] = Cookie(None), 
    db: Session = Depends(database.get_db)
):
    if not user_session_id:
        raise HTTPException(status_code=401, detail="Unauthorized. Please login.")
    
    user = db.query(database.User).filter(database.User.google_id == user_session_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    try:
        refresh_token = encryption.decrypt_token(user.encrypted_refresh_token)
        credentials = google_auth.credentials_from_refresh_token(refresh_token)
        sheets_service = google_auth.get_google_service(credentials, 'sheets', 'v4')

        # 1. Get all sheet names from the spreadsheet
        sheet_metadata = sheets_service.spreadsheets().get(spreadsheetId=sync_request.spreadsheet_id).execute()
        sheets = sheet_metadata.get('sheets', '')
        sheet_names = [sheet['properties']['title'] for sheet in sheets]
        
        total_rows_processed = 0
        
        # 2. Loop through each sheet and sync its data
        for sheet_name in sheet_names:
            logger.info(f"Syncing sheet: {sheet_name}")
            result = sheets_service.spreadsheets().values().get(
                spreadsheetId=sync_request.spreadsheet_id, range=f"'{sheet_name}'!A:D"
            ).execute()
            
            rows = result.get('values', [])
            if not rows or len(rows) <= 1:
                continue

            data_rows = rows[1:]
            invoices_to_upsert = []
            for row in data_rows:
                if len(row) < 4 or not row[0]: continue
                try:
                    invoices_to_upsert.append({
                        "invoice_id": row[0],
                        "customer_name": row[1],
                        "amount": float(row[2]),
                        "status": row[3],
                        "spreadsheet_id": sync_request.spreadsheet_id,
                        "sheet_name": sheet_name
                    })
                except (ValueError, IndexError) as e:
                    logger.warning(f"Skipping malformed row in sheet '{sheet_name}': {row}. Error {e}")

            if invoices_to_upsert:
                stmt = pg_insert(database.Invoice).values(invoices_to_upsert)
                update_stmt = stmt.on_conflict_do_update(
                    index_elements=['invoice_id', 'spreadsheet_id', 'sheet_name'],
                    set_={
                        'customer_name': stmt.excluded.customer_name,
                        'amount': stmt.excluded.amount,
                        'status': stmt.excluded.status,
                        'synced_at': text('NOW()')
                    }
                )
                db.execute(update_stmt)
                db.commit()
                total_rows_processed += len(invoices_to_upsert)

        msg = f"Sync complete! {total_rows_processed} rows processed across {len(sheet_names)} sheets."
        logger.info(msg)
        
        synced_sheets_data = get_synced_data(db)
        return SyncResult(success=True, message=msg, synced_sheets=synced_sheets_data)

    except Exception as e:
        logger.error(f"Sync failed for user {user.google_id}: {e}", exc_info=True)
        db.rollback()
        # If the sync fails (e.g., DB error), return an empty dict
        # instead of trying to query the DB again, which would cause a crash.
        synced_sheets_data = {}
        # Create a more specific error message to send to the frontend
        error_message = f"Sync failed: {str(e)}"
        return JSONResponse(
            status_code=500,
            content=SyncResult(
                success=False, 
                message=error_message, 
                error=str(e),
                synced_sheets=synced_sheets_data
            ).model_dump(exclude_none=True)
        )
