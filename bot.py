import asyncio
import os
from parser import parse_message

from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from dotenv import load_dotenv

from sheets import add_rows

load_dotenv()

TOKEN = os.getenv("TELEGRAM_TOKEN")

bot = Bot(token=TOKEN)
dp = Dispatcher()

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


@dp.message(Command("start", "help"))
async def start_handler(message: types.Message):
    await message.answer(HELP_TEXT, parse_mode="Markdown")


@dp.message()
async def handle_message(message: types.Message):
    text = message.text or ""

    try:
        data = parse_message(text)
        added = add_rows(data)

        # Build confirmation
        parcels = data["parcels"]
        if parcels > 1:
            lines = [
                f"✅ *{len(added)} parcelas lançadas* para *{data['description']}*\n"
            ]
            for r in added:
                lines.append(
                    f"  📅 {r['date']}  |  {r['parc']}  |  R${r['amount']:.2f}  |  {r['t_type']}"
                )
            answer = "\n".join(lines)
        else:
            r = added[0]
            answer = (
                f"✅ *Registro salvo!*\n"
                f"📅 Data: {r['date']}\n"
                f"📝 Descrição: {data['description']}\n"
                f"💵 Valor: R${data['amount']:.2f}\n"
                f"🏦 Conta: {data['account']}\n"
                f"💳 Crédito: {data['is_credit'] or 'Não'}\n"
                f"📊 Tipo: {data['transaction_type']}\n"
                f"🏷 Categoria: {data['category'] or '—'}"
            )

        await message.answer(answer, parse_mode="Markdown")

    except ValueError as e:
        await message.answer(
            f"⚠️ Não consegui entender a mensagem.\n_{e}_\n\nDigite /help para ver exemplos.",
            parse_mode="Markdown",
        )
    except Exception as e:
        await message.answer(f"❌ Erro inesperado: {e}")


async def main():
    print("Bot online...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
