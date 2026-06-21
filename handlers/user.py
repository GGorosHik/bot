from aiogram import Router, F
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery, Contact
from sqlalchemy.orm import Session
from database import SessionLocal
from models import Application, StatusEnum
from states import UserApplicationFSM
from utils import can_apply, notify_user
from keyboards import main_menu_kb, contact_kb
from config import ADMIN_CHAT_ID
import logging

router = Router()
logger = logging.getLogger(__name__)

async def start_application(message: Message, state: FSMContext):
    user_id = message.from_user.id
    logger.info(f"🔹 Пользователь {user_id} нажал «Подать заявку»")
    with SessionLocal() as session:
        if not can_apply(session, user_id):
            await message.answer(
                "⚠️ Вы уже подавали заявку за последние 24 часа.\n"
                "Проверьте статус командой /status.",
                reply_markup=None  # убираем клавиатуру
            )
            return
    await state.set_state(UserApplicationFSM.waiting_for_role)
    await message.answer("📝 Укажите вашу роль во флуде.\nПримеры: Main, Backup, Scam, Support и т.д.")

@router.message(StateFilter(UserApplicationFSM.waiting_for_role))
async def process_role(message: Message, state: FSMContext):
    role = message.text.strip()
    if not role:
        await message.answer("❌ Роль не может быть пустой. Попробуйте снова.")
        return
    await state.update_data(role=role)
    await state.set_state(UserApplicationFSM.waiting_for_contact)
    logger.info(f"🔹 Пользователь {message.from_user.id} ввёл роль: {role}")
    await message.answer(
        "📱 Теперь отправьте номер телефона, нажав кнопку ниже.",
        reply_markup=contact_kb()
    )

@router.message(StateFilter(UserApplicationFSM.waiting_for_contact), F.contact)
async def process_contact(message: Message, state: FSMContext):
    logger.info(f"🔹 Получен контакт от {message.from_user.id}")
    contact: Contact = message.contact
    user_id = message.from_user.id

    if contact.user_id != user_id:
        await message.answer("❌ Отправьте свой контакт, а не чужой.")
        return

    phone_number = contact.phone_number
    username = message.from_user.username or f"user_{user_id}"

    data = await state.get_data()
    role = data.get("role", "не указана")

    with SessionLocal() as session:
        if not can_apply(session, user_id):
            await message.answer(
                "⚠️ За время ожидания вы уже подали заявку.\n"
                "Проверьте статус через /status.",
                reply_markup=None  # убираем клавиатуру
            )
            await state.clear()
            return

        app = Application(
            user_id=user_id,
            username=username,
            role=role,
            status=StatusEnum.pending
        )
        session.add(app)
        session.commit()
        session.refresh(app)

        from keyboards import application_actions_kb
        admin_text = (
            f"📨 *Новая заявка!*\n\n"
            f"👤 Пользователь: [{message.from_user.full_name}](tg://user?id={user_id})\n"
            f"🆔 ID: `{user_id}`\n"
            f"👤 Username: @{username if username else 'нет'}\n"
            f"📞 Телефон: `{phone_number}`\n"
            f"🎯 Роль: `{role}`\n"
            f"📅 Дата: {app.created_at.strftime('%d.%m.%Y %H:%M')}"
        )

        logger.info(f"🔹 Отправка заявки #{app.id} в админ-группу {ADMIN_CHAT_ID}")
        try:
            sent = await message.bot.send_message(
                ADMIN_CHAT_ID,
                admin_text,
                parse_mode="Markdown",
                reply_markup=application_actions_kb(app.id)
            )
            app.message_id_in_admin_chat = sent.message_id
            session.commit()
            logger.info(f"✅ Заявка #{app.id} отправлена, message_id={sent.message_id}")
        except Exception as e:
            logger.error(f"❌ Ошибка отправки в группу: {e}")
            await message.answer("❌ Ошибка отправки заявки. Попробуйте позже.")
            session.delete(app)
            session.commit()
            await state.clear()
            return

    # После успешной отправки – убираем клавиатуру полностью
    await message.answer(
        "✅ Заявка отправлена! Статус можно проверить командой /status.",
        reply_markup=None
    )
    await state.clear()

@router.message(StateFilter(UserApplicationFSM.waiting_for_contact))
async def process_contact_invalid(message: Message, state: FSMContext):
    await message.answer(
        "❌ Отправьте номер телефона, нажав кнопку ниже.\n"
        "Или отмените действие командой /cancel.",
        reply_markup=contact_kb()
    )

@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Действие отменено.", reply_markup=main_menu_kb())