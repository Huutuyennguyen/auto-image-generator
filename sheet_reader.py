import gspread
from google.oauth2.service_account import Credentials
import config

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets.readonly",
]

REQUIRED_COLUMNS = {"collection", "prompt", "negative_prompt", "style"}


def get_sheet_data() -> list[dict]:
    """Read all rows from Google Sheet and return as list of dicts.

    Expected columns: collection, prompt, negative_prompt, style
    """
    creds = Credentials.from_service_account_file(
        config.GOOGLE_CREDENTIALS_PATH, scopes=SCOPES
    )
    client = gspread.authorize(creds)
    spreadsheet = client.open_by_key(config.GOOGLE_SHEET_ID)
    worksheet = spreadsheet.worksheet(config.GOOGLE_SHEET_NAME)

    records = worksheet.get_all_records()

    if not records:
        print("[SheetReader] No data found in sheet.")
        return []

    # Validate columns
    headers = set(records[0].keys())
    missing = REQUIRED_COLUMNS - headers
    if missing:
        raise ValueError(
            f"[SheetReader] Missing columns in sheet: {missing}. "
            f"Required: {REQUIRED_COLUMNS}"
        )

    # Filter out empty rows (no prompt)
    rows = [r for r in records if r.get("prompt", "").strip()]
    print(f"[SheetReader] Loaded {len(rows)} rows from sheet.")
    return rows
