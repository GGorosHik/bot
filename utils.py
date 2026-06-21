import re
import logging
from datetime import datetime, timedelta
from aiogram import Bot
from sqlalchemy.orm import Session
from models import Application
from config import ADMIN_CHAT_ID

logger = logging.getLogger(__name__)

def validate_username(username: str) -> bool:
    return bool(re.match(r"^@[A-Za-z0-9_]{5,}$", username))

async def is_admin(bot: Bot, chat_id: int, user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(chat_id, user_id)
        return member.status in ("administrator", "creator")
    except:
        return False

def can_apply(session: Session, user_id: int) -> bool:
    now = datetime.utcnow()
    last = session.query(Application).filter(
        Application.user_id == user_id,
        Application.created_at >= now - timedelta(hours=24)
    ).order_by(Application.created_at.desc()).first()
    if last:
        remaining = (last.created_at + timedelta(hours=24) - now).total_seconds() / 3600
        logger.info(f"Лимит: пользователь {user_id} уже подавал заявку #{last.id}, осталось ждать {remaining:.1f} ч.")
        return False
    else:
        logger.info(f"Лимит: пользователь {user_id} может подать заявку.")
        return True

def get_last_application(session: Session, user_id: int):
    return session.query(Application).filter(
        Application.user_id == user_id
    ).order_by(Application.created_at.desc()).first()

async def notify_user(bot: Bot, user_id: int, text: str):
    try:
        await bot.send_message(user_id, text, parse_mode="Markdown")
    except Exception as e:
        logger.warning(f"Не удалось уведомить {user_id}: {e}")

async def update_application_message(bot: Bot, chat_id: int, message_id: int, status_text: str):
    try:
        await bot.edit_message_text(
            chat_id=chat_id,
            message_id=message_id,
            text=status_text,
            parse_mode="Markdown"
        )
    except Exception as e:
        logger.warning(f"Не удалось обновить сообщение: {e}")