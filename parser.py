import re
from datetime import datetime


def parse_message(text: str) -> dict:
    original = text
    text = text.lower()

    # ── amount ──────────────────────────────────────────────────────────────
    match_amount = re.search(r"r?\$?\s*(\d+[.,]\d{2}|\d+)", text)
    if not match_amount:
        raise ValueError("Não encontrei um valor na mensagem.")
    amount = float(match_amount.group(1).replace(",", "."))

    # ── parcels  (e.g. "3x", "em 6x", "6 vezes") ───────────────────────────
    parcel_match = re.search(r"(\d+)\s*[xX×]|em\s+(\d+)\s*(?:vezes|parcelas?)", text)
    if parcel_match:
        parcels = int(parcel_match.group(1) or parcel_match.group(2))
    else:
        parcels = 1

    # ── current parcel index (e.g. "3/6") ───────────────────────────────────
    index_match = re.search(r"(\d+)/(\d+)", text)
    if index_match:
        current_parcel = int(index_match.group(1))
        parcels = int(index_match.group(2))
    else:
        current_parcel = 1

    # ── account ─────────────────────────────────────────────────────────────
    if "nubank" in text or "nu " in text:
        account = "Nubank"
    else:
        account = "INTER"

    # ── is credit ───────────────────────────────────────────────────────────
    is_credit = (
        "💳 Credit Card"
        if ("credito" in text or "crédito" in text or "credit" in text)
        else ""
    )

    # ── transaction type ────────────────────────────────────────────────────
    if any(w in text for w in ("gastei", "comprei", "paguei", "gasto")):
        transaction_type = "Expense"
    elif any(w in text for w in ("recebi", "salário", "salario", "entrada", "renda")):
        transaction_type = "Income"
    elif any(
        w in text for w in ("investi", "investimento", "investir", "cdb", "tesouro")
    ):
        transaction_type = "Investiment"
    else:
        transaction_type = "Expense"  # default

    # ── category (simple keyword map — expand as needed) ────────────────────
    category_map = {
        "Streaming": ["netflix", "spotify", "disney", "prime", "hbo", "streaming"],
        "Contas de Casa": [
            "internet",
            "luz",
            "água",
            "agua",
            "aluguel",
            "condomínio",
            "condominio",
            "seguro",
        ],
        "Lazer": ["lazer", "viagem", "cinema", "restaurante", "bar", "jogo"],
        "Eletrônicos": ["celular", "notebook", "computador", "iphone", "eletronico"],
        "Investimentos": ["cdb", "tesouro", "investi", "investimento"],
        "Alimentação": ["mercado", "ifood", "comida", "aliment", "supermercado"],
        "Saúde": [
            "farmácia",
            "farmacia",
            "médico",
            "medico",
            "saúde",
            "saude",
            "plano",
        ],
        "Transporte": [
            "uber",
            "99",
            "gasolina",
            "combustível",
            "combustivel",
            "ônibus",
            "onibus",
        ],
    }
    category = ""
    for cat, keywords in category_map.items():
        if any(kw in text for kw in keywords):
            category = cat
            break

    # ── description (strip known command words & numbers) ───────────────────
    description = original  # preserve original casing
    for noise in [
        "gastei",
        "comprei",
        "paguei",
        "recebi",
        "investi",
        "nubank",
        "inter",
        "crédito",
        "credito",
        "credit",
        "no ",
        "na ",
        "em ",
        "de ",
        "do ",
        "da ",
    ]:
        description = re.sub(noise, "", description, flags=re.IGNORECASE)
    # remove amount and parcel patterns
    description = re.sub(r"r?\$?\s*\d+[.,]\d{2}", "", description, flags=re.IGNORECASE)
    description = re.sub(r"\d+\s*[xX×]", "", description)
    description = re.sub(r"\d+/\d+", "", description)
    description = re.sub(r"\s{2,}", " ", description).strip(" ,.")

    # ── date ────────────────────────────────────────────────────────────────
    date_match = re.search(r"(\d{1,2})[/\-](\d{1,2})(?:[/\-](\d{2,4}))?", text)
    if date_match:
        day = int(date_match.group(1))
        month = int(date_match.group(2))
        year = int(date_match.group(3)) if date_match.group(3) else datetime.now().year
        if year < 100:
            year += 2000
        base_date = datetime(year, month, day)
    else:
        base_date = datetime.now()

    return {
        "description": description,
        "amount": amount,
        "account": account,
        "is_credit": is_credit,
        "transaction_type": transaction_type,
        "category": category,
        "parcels": parcels,
        "current_parcel": current_parcel,
        "base_date": base_date,
    }
