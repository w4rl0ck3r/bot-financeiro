import re
from datetime import datetime

from dateutil.relativedelta import relativedelta

TRANSACTION_TYPES = {
    "gastei": "Expense",
    "comprei": "Expense",
    "paguei": "Expense",
    "recebi": "Income",
    "investi": "Investiment",
}

ACCOUNTS = {"nubank", "inter"}

CREDIT_KEYWORDS = {"crédito", "credito", "credit"}


CATEGORY_MAP = {
    "Streaming": ["netflix", "spotify", "disney", "prime", "hbo", "deezer"],
    "Contas de Casa": [
        "internet",
        "luz",
        "água",
        "agua",
        "aluguel",
        "condomínio",
        "condominio",
        "seguro",
        "conta",
    ],
    "Lazer": [
        "cinema",
        "teatro",
        "show",
        "viagem",
        "bar",
        "balada",
        "lazer",
        "jogo",
        "steam",
        "playstation",
        "xbox",
    ],
    "Eletrônicos": ["celular", "notebook", "computador", "iphone", "fone", "tablet"],
    "Investimentos": ["cdb", "tesouro", "fundo", "ação", "acao", "etf"],
    "Alimentação": [
        "mercado",
        "ifood",
        "restaurante",
        "comida",
        "lanche",
        "supermercado",
        "padaria",
    ],
    "Saúde": [
        "farmácia",
        "farmacia",
        "médico",
        "medico",
        "dentista",
        "psicólogo",
        "psicologo",
        "plano",
        "remédio",
        "remedio",
    ],
    "Transporte": [
        "uber",
        "99",
        "gasolina",
        "combustível",
        "combustivel",
        "ônibus",
        "onibus",
        "metrô",
        "metro",
        "passagem",
    ],
}


def _detect_category(text: str) -> str:
    lower = text.lower()
    for category, keywords in CATEGORY_MAP.items():
        if any(kw in lower for kw in keywords):
            return category
    return ""


def _parse_amount(token: str) -> float:
    token = token.replace(",", ".")
    try:
        return float(token)
    except ValueError:
        raise ValueError(f"Valor inválido: '{token}'. Use números como 150 ou 99,90.")


def _parse_parcels(token: str) -> tuple[int, int]:
    token = token.strip().lower()

    match_x = re.fullmatch(r"(\d+)[xX×]", token)
    if match_x:
        total = int(match_x.group(1))
        if total < 2:
            raise ValueError("Parcelamento deve ter pelo menos 2x.")
        return 1, total

    match_slash = re.fullmatch(r"(\d+)/(\d+)", token)
    if match_slash:
        current = int(match_slash.group(1))
        total = int(match_slash.group(2))
        if current < 1 or current > total:
            raise ValueError(
                f"Parcela atual ({current}) inválida para total ({total})."
            )
        return current, total

    raise ValueError(f"Formato de parcela inválido: '{token}. Use '3x ou '2/6'")


def _parse_date(token: str) -> datetime:
    parts = token.strip().split("/")
    try:
        if len(parts) == 2:
            day, month = int(parts[0]), int(parts[1])
            year = datetime.now().year
        elif len(parts) == 3:
            day, month, year = int(parts[0]), int(parts[1]), int(parts[2])
            if year < 100:
                year += 2000
        else:
            raise ValueError()
        return datetime(year, month, day)
    except (ValueError, IndexError):
        raise ValueError(f"Data inválida: '{token}'. Use dd/mm ou dd/mm/aaaa.")


def parse_message(text: str) -> dict:
    text = text.lower()

    manual_category = ""
    cat_match = re.search(r"#(\S+)", text)
    if cat_match:
        manual_category = cat_match.group(1).capitalize()
        text = text[: cat_match.start()].strip()

    segments = [s.strip() for s in text.split("/")]
    first = segments[0]
    extras = segments[1:]
    tokens = first.split()

    if not tokens:
        raise ValueError("Mensagem vazia.")

    type_token = tokens[0].lower()
    if type_token not in TRANSACTION_TYPES:
        known = ", ".join(TRANSACTION_TYPES.keys())
        raise ValueError(f"Tipo desconhecido: '{tokens[0]}'. Use: {known}.")
    transaction_type = TRANSACTION_TYPES[type_token]

    if len(tokens) < 2:
        raise ValueError("Informe o valor após o tipo. Ex: gastei 50 uber")

    amount = _parse_amount((tokens[1]))

    description = " ".join(tokens[2:]).strip()
    if not description:
        raise ValueError("Informe uma descrição. Ex: gastei 50 uber")

    account = "INTER"  # default
    is_credit = ""
    parcels = 1
    current_parcel = 1
    base_date = datetime.now()

    for seg in extras:
        seg_lower = seg.lower()

        if seg_lower in ACCOUNTS:
            account = seg.upper() if seg_lower == "inter" else "Nubank"

        elif seg_lower in CREDIT_KEYWORDS:
            is_credit = "💳 Credit Card"

        elif re.fullmatch(r"\d+[xX×]", seg_lower):
            current_parcel, parcels = _parse_parcels(seg)

        elif re.fullmatch(r"\d+[xX×]", seg_lower):
            parts = seg_lower.split("/")
            left, right = int(parts[0]), int(parts[1])

            if left <= 31 and right <= 12 and left > right:
                base_date = _parse_date(seg)
            elif right > 12:
                current_parcel, parcels = _parse_parcels(seg)
            else:
                raise ValueError(
                    f"Segmento não reconhecido: '{seg}'.\n"
                    f"Esperado: conta (inter/nubank), crédito, parcelas (3x ou 2/6) ou data (dd/mm ou dd/mm/aaaa)."
                )

    category = manual_category or _detect_category(description)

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
