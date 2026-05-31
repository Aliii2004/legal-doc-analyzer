from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Message, CallbackQuery

from database.session import AsyncSessionLocal
from database.crud import get_or_create_user


class UserMiddleware(BaseMiddleware):
    """Har so'rovda userni DB'ga saqlash/topish"""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user = None

        if isinstance(event, Message):
            tg_user = event.from_user
        elif isinstance(event, CallbackQuery):
            tg_user = event.from_user
        else:
            tg_user = None

        if tg_user:
            async with AsyncSessionLocal() as db:
                user = await get_or_create_user(
                    db,
                    telegram_id=tg_user.id,
                    username=tg_user.username,
                    full_name=tg_user.full_name,
                )
                data["db_user"] = user
                data["db"] = db
                return await handler(event, data)

        return await handler(event, data)
