import inspect
from aiogram import Router, F
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery
from database import SessionLocal
from models import Application, StatusEnum
from states import AdminRejectFSM
from utils import is_admin, notify_user, update_application_message
from keyboards import reject_reasons_kb, cancel_kb, main_menu_kb
from config import ADMIN_CHAT_ID
import logging

router = Router()
logger = logging.getLogger(__name__)

def admin_callback_only(func):
    async def wrapper(callback: CallbackQuery, *args, **kwargs):
        if callback.message.chat.id != ADMIN_CHAT_ID:
            await callback.answer("Это действие доступно только в админ-группе.", show_alert=True)
            return
        if not await is_admin(callback.bot, ADMIN_CHAT_ID, callback.from_user.id):
            await callback.answer("⛔ Только администраторы могут выполнять это действие.", show_alert=True)
            return
        sig = inspect.signature(func)
        params = sig.parameters
        call_args = {}
        if 'callback' in params:
            call_args['callback'] = callback
        if 'state' in params:
            call_args['state'] = kwargs.get('state')
        return await func(**call_args)
    return wrapper

def admin_only(func):
    async def wrapper(message: Message, *args, **kwargs):
        if message.chat.id != ADMIN_CHAT_ID:
            return
        if not await is_admin(message.bot, ADMIN_CHAT_ID, message.from_user.id):
            await message.answer("⛔ Только администраторы могут выполнять это действие.")
            return
        return await func(message, *args, **kwargs)
    return wrapper

@router.callback_query(F.data.startswith("approve_"))
@admin_callback_only
async def approve_application(callback: CallbackQuery):
    app_id = int(callback.data.split("_")[1])
    logger.info(f"Админ {callback.from_user.id} одобряет заявку {app_id}")
    with SessionLocal() as session:
        app = session.query(Application).filter(Application.id == app_id).first()
        if not app:
            await callback.answer("Заявка не найдена.", show_alert=True)
            return
        if app.status != StatusEnum.pending:
            await callback.answer("Эта заявка уже обработана.", show_alert=True)
            return
        app.status = StatusEnum.approved
        session.commit()

        new_text = f"✅ *ЗАЯВКА ПРИНЯТА*\n\n"
        new_text += f"Пользователь: [{app.username}](tg://user?id={app.user_id})\n"
        new_text += f"Роль: `{app.role}`"
        await update_application_message(
            callback.bot,
            ADMIN_CHAT_ID,
            app.message_id_in_admin_chat,
            new_text
        )
        await notify_user(
            callback.bot,
            app.user_id,
            f"🎉 Ваша заявка на роль `{app.role}` одобрена!\nДобро пожаловать в команду!"
        )
        await callback.answer("Заявка принята!")
        await callback.message.delete()

@router.callback_query(F.data.startswith("reject_reason_"))
@admin_callback_only
async def reject_with_reason(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split("_", 3)
    app_id = int(parts[2])
    reason = parts[3]
    logger.info(f"Админ {callback.from_user.id} отклонил заявку {app_id} с причиной: {reason}")
    await finalize_rejection(callback.bot, callback.message, app_id, reason, callback.from_user.id)
    await callback.answer("Заявка отклонена.")
    await state.clear()

@router.callback_query(F.data.startswith("reject_other_"))
@admin_callback_only
async def reject_other_reason_start(callback: CallbackQuery, state: FSMContext):
    app_id = int(callback.data.split("_")[2])
    logger.info(f"Админ {callback.from_user.id} выбрал 'Другую причину' для заявки {app_id}")
    await state.update_data(app_id=app_id)
    await state.set_state(AdminRejectFSM.waiting_for_reason)
    await callback.message.answer(
        "Введите текст причины отклонения (можно отменить командой /cancel):",
        reply_markup=cancel_kb()
    )
    await callback.answer()

@router.callback_query(F.data.startswith("reject_"))
@admin_callback_only
async def reject_application_start(callback: CallbackQuery, state: FSMContext):
    app_id = int(callback.data.split("_")[1])
    logger.info(f"Админ {callback.from_user.id} начал отклонение заявки {app_id}")
    with SessionLocal() as session:
        app = session.query(Application).filter(Application.id == app_id).first()
        if not app or app.status != StatusEnum.pending:
            await callback.answer("Заявка уже обработана.", show_alert=True)
            return
    await state.update_data(app_id=app_id)
    await state.set_state(AdminRejectFSM.waiting_for_reason)
    await callback.message.answer(
        "Выберите причину отклонения или нажмите '✏️ Другая причина' для ввода своего текста:",
        reply_markup=reject_reasons_kb(app_id)
    )
    await callback.answer()

@router.message(StateFilter(AdminRejectFSM.waiting_for_reason), F.chat.id == ADMIN_CHAT_ID)
@admin_only
async def receive_reason_text(message: Message, state: FSMContext):
    data = await state.get_data()
    app_id = data.get("app_id")
    if not app_id:
        await message.answer("Ошибка: не найден ID заявки. Попробуйте заново.")
        await state.clear()
        return
    reason = message.text.strip()
    if not reason:
        await message.answer("Причина не может быть пустой. Попробуйте снова или отмените.")
        return
    logger.info(f"Админ {message.from_user.id} ввёл причину для заявки {app_id}: {reason}")
    await finalize_rejection(message.bot, message, app_id, reason, message.from_user.id)
    await state.clear()
    await message.answer("Заявка отклонена.")

async def finalize_rejection(bot, msg, app_id: int, reason: str, admin_id: int):
    with SessionLocal() as session:
        app = session.query(Application).filter(Application.id == app_id).first()
        if not app or app.status != StatusEnum.pending:
            await msg.answer("Заявка уже обработана или не найдена.")
            return
        app.status = StatusEnum.rejected
        app.reject_reason = reason
        session.commit()

        new_text = f"❌ *ЗАЯВКА ОТКЛОНЕНА*\n\n"
        new_text += f"Пользователь: [{app.username}](tg://user?id={app.user_id})\n"
        new_text += f"Роль: `{app.role}`\n"
        new_text += f"Причина: {reason}"
        await update_application_message(
            bot,
            ADMIN_CHAT_ID,
            app.message_id_in_admin_chat,
            new_text
        )
        await notify_user(
            bot,
            app.user_id,
            f"❌ Ваша заявка на роль `{app.role}` отклонена.\n"
            f"Причина: {reason}\n\n"
            f"Вы можете подать новую заявку через 24 часа."
        )
        await msg.delete()

@router.callback_query(F.data == "cancel_reject")
async def cancel_reject(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.delete()
    await callback.answer("Отмена ввода причины.")

@router.message(Command("cancel"), StateFilter(AdminRejectFSM.waiting_for_reason))
async def admin_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Отменено.", reply_markup=main_menu_kb())