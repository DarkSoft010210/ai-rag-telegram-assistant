"""Optional private-chat bot. Uses the local index and never forwards conversations."""

import asyncio
import os
import re

from aiogram import Bot, Dispatcher, F, Router
from aiogram.enums import ChatType
from aiogram.types import Message

from src.support import SupportDesk

desk = SupportDesk()
router = Router()
router.message.filter(F.chat.type == ChatType.PRIVATE)


def reply(text: str) -> str:
    question = text.strip()
    if question in {"/start", "/help"}:
        return (
            "Справочная магазина «Посылка». Напишите вопрос о доставке или возврате без личных данных.\n"
            "Try a question about delivery or returns. Please leave out personal details."
        )
    ru = bool(re.search("[а-яё]", question, re.I))
    if len(question) < 2 or len(question) > 500:
        return "Напишите от 2 до 500 символов." if ru else "Use 2 to 500 characters."
    result = desk.resolve(question, "ru" if ru else "en")
    if result["route"] == "operator":
        if result["reason"] in ("multiple", "ambiguous"):
            return "Пожалуйста, задайте по одному вопросу." if ru else "Please ask one question at a time."
        if ru:
            return "В справке нет точного ответа. Нужна проверка оператора. В демо сообщения никому не пересылаются."
        return "The handbook cannot resolve this. An operator should check it. This demo forwards no messages."
    source = result["source"]
    return f"{result['answer']}\n\n§ {source['section']} · {source['title']}\n{source['detail']}"


@router.message(F.text)
async def on_question(message: Message) -> None:
    await message.answer(reply(message.text or ""))


async def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN to run a private test bot.")
    dispatcher = Dispatcher()
    dispatcher.include_router(router)
    async with Bot(token) as bot:
        await dispatcher.start_polling(bot, allowed_updates=["message"])


if __name__ == "__main__":
    asyncio.run(main())
