import asyncio
import os

from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.utils.keyboard import InlineKeyboardBuilder
from dotenv import load_dotenv

from agent import parse_message
from sheets import add_rows

load_dotenv()

TOKEN = os.getenv("TELEGRAM_TOKEN")
MY_USER_ID = int(os.getenv("MY_TELEGRAM_ID", "0"))

bot = Bot(token=TOKEN)
dp = Dispatcher()


# ── Auth ──────────────────────────────────────────────────────────────────────


def is_authorized(user_id: int) -> bool:
    return MY_USER_ID == 0 or user_id == MY_USER_ID


# ── Helpers ───────────────────────────────────────────────────────────────────

HELP_TEXT = """
💰 *Bot Financeiro* — escreva naturalmente!

Sem sintaxe fixa. Só descrever o que aconteceu:

`gastei 50 no uber`
`comprei uma geladeira por 1800 em 6x no crédito do nubank`
`fui ao cinema ontem ver o Project Hail Mary, gastei 45 no nubank`
`recebi meu salário de 5000 hoje`
`investi 1000 no CDB do inter`
`paguei a fatura do nubank de 2300`
`gastei 80 no mercado hoje de manhã`

O bot entende datas relativas, parcelamentos, contas e categorias automaticamente.
"""


def _build_summary(data: dict) -> str:
    parcels = data["parcels"]
    amount = data["amount"]
    parcel_amount = round(amount / parcels, 2) if parcels > 1 else amount
    is_credit_str = "Sim 💳" if data["is_credit"] else "Não"
    date_str = data["base_date"].strftime("%d/%m/%Y")

    parc_line = (
        f"📦 Parcelas: {data['current_parcel']}/{parcels} (R$ {parcel_amount:.2f} cada)\n"
        if parcels > 1
        else ""
    )

    return (
        f"📋 *Confirmar lançamento?*\n\n"
        f"📝 Descrição: {data['description']}\n"
        f"💵 Valor: R$ {amount:.2f}\n"
        f"{parc_line}"
        f"🏦 Conta: {data['account']}\n"
        f"💳 Crédito: {is_credit_str}\n"
        f"📊 Tipo: {data['transaction_type']}\n"
        f"🏷 Categoria: {data['category'] or '—'}\n"
        f"📅 Data: {date_str}"
    )


def _confirmation_keyboard() -> types.InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Confirmar", callback_data="confirm")
    builder.button(text="❌ Cancelar", callback_data="cancel")
    builder.adjust(2)
    return builder.as_markup()


# Cache em memória: user_id → parsed data
pending: dict[int, dict] = {}


# ── Handlers ──────────────────────────────────────────────────────────────────


@dp.message(Command("start", "help"))
async def help_handler(message: types.Message):
    if not is_authorized(message.from_user.id):
        return
    await message.answer(HELP_TEXT, parse_mode="Markdown")


@dp.message(F.text)
async def handle_message(message: types.Message):
    if not is_authorized(message.from_user.id):
        await message.answer("⛔ Acesso negado.")
        return

    thinking = await message.answer("🤔 Analisando...")

    try:
        data = parse_message(message.text.strip())
    except ValueError as e:
        await thinking.edit_text(f"⚠️ {e}")
        return
    except RuntimeError as e:
        await thinking.edit_text(f"❌ {e}")
        return

    pending[message.from_user.id] = data

    await thinking.edit_text(
        _build_summary(data),
        parse_mode="Markdown",
        reply_markup=_confirmation_keyboard(),
    )


@dp.callback_query(F.data == "confirm")
async def on_confirm(callback: types.CallbackQuery):
    data = pending.pop(callback.from_user.id, None)

    if not data:
        await callback.message.edit_text("⚠️ Nenhum lançamento pendente.")
        return

    try:
        inserted = add_rows(data)
    except Exception as e:
        await callback.message.edit_text(f"❌ Erro ao salvar na planilha: {e}")
        return

    if data["parcels"] > 1:
        lines = [f"✅ *{len(inserted)} parcelas salvas* — {data['description']}\n"]
        for r in inserted:
            lines.append(
                f"  📅 {r['date']}  {r['parc']}  R$ {r['amount']:.2f}  {r['t_type']}"
            )
        text = "\n".join(lines)
    else:
        r = inserted[0]
        text = f"✅ Salvo! *{data['description']}* · R$ {r['amount']:.2f} · {r['date']}"

    await callback.message.edit_text(text, parse_mode="Markdown")
    await callback.answer()


@dp.callback_query(F.data == "cancel")
async def on_cancel(callback: types.CallbackQuery):
    pending.pop(callback.from_user.id, None)
    await callback.message.edit_text("❌ Lançamento cancelado.")
    await callback.answer()


# ── Entry point ───────────────────────────────────────────────────────────────


async def main():
    print("Bot online...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
