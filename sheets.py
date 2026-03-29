from datetime import datetime

import gspread
from dateutil.relativedelta import relativedelta
from google.oauth2.service_account import Credentials

SCOPE = [
    "https://spreadsheets.google.com/feeds",
    "https://www.googleapis.com/auth/drive",
]

creds = Credentials.from_service_account_file("credentials.json", scopes=SCOPE)
client = gspread.authorize(creds)

spreadsheet = client.open_by_key("13YWd2PxcHxpN7MXnOP8pwFFzi5_S0ULbF3kTcfwVPak")
sheet = spreadsheet.worksheet("DATA")


def _fmt_date(dt: datetime) -> str:
    return dt.strftime("%d/%m/%Y")


def add_rows(data: dict) -> list[dict]:
    """
    Adds one row per parcel.
    - First parcel (current_parcel): uses transaction_type from data
    - Future parcels: transaction_type left empty (not paid yet)
    Returns a list of row dicts for confirmation messages.
    """
    parcels = data["parcels"]
    current = data["current_parcel"]  # which parcel this message refers to (1-indexed)
    base_date = data["base_date"]
    description = data["description"]
    amount = data["amount"]
    account = data["account"]
    is_credit = data["is_credit"]
    transaction_type = data["transaction_type"]
    category = data["category"]

    # parcel value = total amount / parcels
    parcel_amount = round(amount / parcels, 2) if parcels > 1 else amount

    added_rows = []

    for i in range(current, parcels + 1):
        # shift date by (i - current) months
        parcel_date = base_date + relativedelta(months=(i - current))

        parc_label = f"{i}/{parcels}" if parcels > 1 else ""

        # only the current parcel gets the transaction type;
        # future ones stay empty until paid
        t_type = transaction_type if i == current else ""

        row = [
            _fmt_date(parcel_date),  # Date
            description,  # Description
            parcel_amount,  # Amount
            account,  # Account
            parc_label,  # Parc
            is_credit,  # Is Credit?
            t_type,  # Transaction Type
            category,  # Category
            "",  # Status
        ]
        sheet.append_row(row, value_input_option="USER_ENTERED")
        added_rows.append(
            {
                "date": _fmt_date(parcel_date),
                "parc": parc_label or "—",
                "amount": parcel_amount,
                "t_type": t_type or "(pendente)",
            }
        )

    return added_rows
