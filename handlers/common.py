from aiogram import Router, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from sqlalchemy.orm import Session
from database import SessionLocal
from models import StatusEnum
from utils import get_last_application
from keyboards import main_menu_kb
import logging

router = Router()
logger = logging.getLogger(__name__)

@router.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(
        "👋 Привет! Я бот для подачи заявок на роль во флуде.\n"
        "Нажми кнопку ниже, чтобы начать.",
        reply_markup=main_menu_kb()  # только «Подать заявку»
    )

@router.message(Command("status"))
async def cmd_status(message: Message):
    user_id = message.from_user.id
    with SessionLocal() as session:
        app = get_last_application(session, user_id)
        if not app:
            await message.answer("У вас нет поданных заявок.")
            return
        status_map = {
            StatusEnum.pending: "⏳ На рассмотрении",
            StatusEnum.approved: "✅ Принята",
            StatusEnum.rejected: f"❌ Отклонена (причина: {app.reject_reason or 'не указана'})"
        }
        text = f"📋 *Ваша последняя заявка*\n"
        text += f"Роль: `{app.role}`\n"
        text += f"Username: @{app.username or 'не указан'}\n"
        text += f"Статус: {status_map[app.status]}\n"
        text += f"Дата: {app.created_at.strftime('%d.%m.%Y %H:%M')}"
        await message.answer(text, parse_mode="Markdown")

@router.callback_query(F.data == "apply")
async def callback_apply(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    from handlers.user import start_application
    await start_application(callback.message, state)

# Удалён обработчик для кнопки статуса