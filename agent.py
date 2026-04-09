"""
agent.py — substitui o parser.py.

Usa o Gemini como agente de extração de intenção financeira.
Recebe uma mensagem em linguagem natural e retorna um dict
estruturado pronto para ser salvo na planilha.
"""

import json
import os
from datetime import datetime

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
MODEL = "gemini-2.5-flash"


# ── Prompt do sistema ─────────────────────────────────────────────────────────


def _build_prompt(user_message: str) -> str:
    today = datetime.now().strftime("%d/%m/%Y")

    return f"""Você é um assistente de finanças pessoais. Sua única função é extrair dados
financeiros de mensagens em português e retornar um JSON estruturado.
 
Hoje é {today}. Use essa data como referência para interpretar expressões como
"ontem", "semana passada", "dia 3", etc.
 
## Contas disponíveis
- INTER (padrão quando não informado)
- Nubank
 
## Categorias disponíveis
- 🏥 Saúde
- 🏠 Contas de Casa
- 📺 Streaming
- 🎓 Educação
- 📚 Cultura
- 🛒 Mercado
- 🚗 Transporte
- 🔧 Manutenção
- 👕 Roupas
- 💻 Eletrônicos
- 🎮 Lazer
- ✈️ Viagens
- 🍔 Restaurantes
- 📈 Investimentos
- 💰 Salário
- 💼 Freelance
- 🧑‍💻 Outros Ganhos
- 🧾 Impostos
- Transferência
- Outros (use quando nenhuma categoria se encaixar)
 
## Tipos de transação
- Expense (gastos, compras, pagamentos)
- Income (receitas, salários, transferências recebidas)
- Investiment (investimentos, aportes, CDB, Tesouro, etc.)
 
## Regras
1. Retorne APENAS o JSON, sem texto adicional, sem blocos de código, sem explicações.
2. O campo "date" deve estar no formato dd/mm/aaaa.
3. Se a compra for parcelada:
   - "parcels" = total de parcelas
   - "current_parcel" = parcela atual (1 se for uma compra nova)
   - "amount" = valor TOTAL da compra (não o valor da parcela)
4. "is_credit" deve ser "💳 Credit Card" se a compra foi no cartão de crédito.
5. Se alguma informação não estiver clara na mensagem, use o valor padrão.
6. A descrição deve ser limpa e capitalizada, sem palavras como "gastei", "comprei", etc.
7. Se a mensagem não for uma transação financeira, retorne um JSON com "error" explicando.
 
## Schema do JSON de resposta
{{
  "description": "string",
  "amount": number,
  "account": "INTER" | "Nubank",
  "is_credit": "💳 Credit Card" | null,
  "transaction_type": "Expense" | "Income" | "Investiment",
  "category": "string",
  "parcels": number,
  "current_parcel": number,
  "date": "dd/mm/aaaa",
  "error": "string | null"
}}
 
## Exemplos
 
Mensagem: "gastei 50 no uber inter"
Resposta: {{"description": "Uber", "amount": 50.0, "account": "INTER", "is_credit": null, "transaction_type": "Expense", "category": "🚗 Transporte", "parcels": 1, "current_parcel": 1, "date": "{today}", "error": null}}
 
Mensagem: "comprei uma geladeira por 1800 no crédito do nubank em 6x"
Resposta: {{"description": "Geladeira", "amount": 1800.0, "account": "Nubank", "is_credit": "💳 Credit Card", "transaction_type": "Expense", "category": "💻 Eletrônicos", "parcels": 6, "current_parcel": 1, "date": "{today}", "error": null}}
 
Mensagem: "recebi meu salário de 5000 hoje no inter"
Resposta: {{"description": "Salário", "amount": 5000.0, "account": "INTER", "is_credit": null, "transaction_type": "Income", "category": "💰 Salário", "parcels": 1, "current_parcel": 1, "date": "{today}", "error": null}}
 
Mensagem: "fui no cinema ontem ver o Project Hail Mary, gastei 45 reais no crédito do nubank"
Resposta: {{"description": "Cinema - Project Hail Mary", "amount": 45.0, "account": "Nubank", "is_credit": "💳 Credit Card", "transaction_type": "Expense", "category": "🎮 Lazer", "parcels": 1, "current_parcel": 1, "date": "{today}", "error": null}}
 
---
 
Mensagem do usuário: "{user_message}"
Resposta:"""


# ── Função principal ──────────────────────────────────────────────────────────


def parse_message(text: str) -> dict:
    """
    Envia a mensagem para o Gemini e retorna os dados estruturados da transação.
    Lança ValueError se a mensagem não for uma transação válida.
    Lança RuntimeError em caso de falha na API.
    """
    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=_build_prompt(text),
            config=types.GenerateContentConfig(
                temperature=0,  # zero criatividade — queremos extração determinística
                max_output_tokens=512,
            ),
        )
    except Exception as e:
        raise RuntimeError(f"Erro ao chamar a API do Gemini: {e}")

    raw = response.text.strip()

    # Remove blocos de código caso o modelo ignore a instrução
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        raise RuntimeError(f"Resposta inválida do Gemini: {raw}")

    # Mensagem não era uma transação financeira
    if data.get("error"):
        raise ValueError(data["error"])

    # Converte a data string para objeto datetime
    try:
        data["base_date"] = datetime.strptime(data.pop("date"), "%d/%m/%Y")
    except (ValueError, KeyError):
        data["base_date"] = datetime.now()

    return data
