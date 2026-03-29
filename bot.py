import asyncio
import json
import os
from parser import parse_message

from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.utils.keyboard import InlineKeyboardBuilder
from dotenv import load_dotenv

from sheets import add_rows

load_dotenv()

TOKEN = os.getenv("TELEGRAM_TOKEN")
MY_USER_ID = int(os.getenv("MY_TELEGRAM_ID", "0"))

bot = Bot(token=TOKEN)
dp = Dispatcher()


def is_authorized(user_id: int) -> bool:
    return MY_USER_ID == 0 or user_id == MY_USER_ID


HELP_TEXT = """
💰 *Bot Financeiro* — como usar:

*Despesa simples:*
`gastei 50 no mercado inter`

*Despesa no crédito:*
`gastei 150 spotify crédito nubank`

*Compra parcelada (lança todas as parcelas futuras):*
`gastei 600 3x geladeira crédito inter`

*Informando parcela atual (e.g. você está na 2ª de 6):*
`gastei 100 2/6 curso crédito nubank`

*Receita:*
`recebi 3000 salário inter`

*Investimento:*
`investi 1000 cdb inter`

Campos opcionais: data (`15/03`), conta (`inter` / `nubank`), crédito (`crédito`/`credito`).
"""


def _build_summary(data: dict) -> str:
    parcels = data["parcels"]
    amount = data["amount"]
    parcel_amount = round(amount / parcels, 2) if parcels > 1 else amount

    parc_line = (
        f"📦 Parcelas: {data['current_parcel']}/{parcels} "
        f"(R$ {parcel_amount:.2f} cada)\n"
        if parcels > 1
        else ""
    )

    return (
        f"📋 *Confirmar lançamento?*\n\n"
        f"📝 Descrição: {data['description']}\n"
        f"💵 Valor: R$ {amount:.2f}\n"
        f"{parc_line}"
        f"🏦 Conta: {data['account']}\n"
        f"💳 Crédito: {data['is_credit'] or 'Não'}\n"
        f"📊 Tipo: {data['transaction_type']}\n"
        f"🏷 Categoria: {data['category'] or '—'}\n"
        f"📅 Data: {data['base_date'].strftime('%d/%m/%Y')}"
    )


def _confirmation_keyboard(data: dict) -> types.InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.button(text="✅ Confirmar", callback_data="confirm")
    builder.button(text="❌ Cancelar", callback_data="cancel")
    builder.adjust(2)
    return builder.as_markup()


pending: dict[int, dict] = {}


@dp.message(Command("start", "help"))
async def help_handler(message: types.Message):
    if not is_authorized(message.from_user.id):
        return
    await message.answer(HELP_TEXT, parse_mode="Mardown")


@dp.message(F.text)
async def handle_message(message: types.Message):
    if not is_authorized(message.from_user.id):
        await message.answer("⛔ Acesso negado.")
        return

    text = message.text.strip()

    try:
        data = parse_message(text)
    except ValueError as e:
        await message.answer(
            f"⚠️ {e}\n\nDigite /help para ver exemplos.",
            parse_mode="Markdown",
        )
        return

    pending[message.from_user.id] = data
    await message.answer(
        _build_summary(data),
        parse_mode="Markdown",
        reply_markup=_confirmation_keyboard(data),
    )


@dp.callback_query(F.data == "confirm")
async def on_confirm(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    data = pending.pop(user_id, None)

    if not data:
        await callback.message.edit_text("⚠️ Nenhum lançamento pendente.")
        return

    try:
        inserted = add_rows(data)
    except Exception as e:
        await callback.message.edit_text(f"❌ Erro ao salvar: {e}")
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
        text = f"  📅 {r['date']}  {r['parc']}  R$ {r['amount']:.2f}  {r['t_type']}"

    await callback.message.edit_text(text, parse_mode="Markdown")
    await callback.answer()


@dp.callback_query(F.data == "cancel")
async def on_cancel(callback: types.CallbackQuery):
    pending.pop(callback.from_user.id, None)
    await callback.message.edit_text("❌ Lançamento cancelado.")
    await callback.answer()


async def main():
    print("Bot online...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
