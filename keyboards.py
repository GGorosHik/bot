from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

def main_menu_kb():
    """Главное меню – только кнопка «Подать заявку»"""
    builder = InlineKeyboardBuilder()
    builder.button(text="📝 Подать заявку", callback_data="apply")
    return builder.as_markup()

def contact_kb():
    button = KeyboardButton(text="📱 Отправить номер телефона", request_contact=True)
    return ReplyKeyboardMarkup(keyboard=[[button]], resize_keyboard=True)

def application_actions_kb(application_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Принять", callback_data=f"approve_{application_id}")
    builder.button(text="❌ Отклонить", callback_data=f"reject_{application_id}")
    return builder.as_markup()

def reject_reasons_kb(application_id: int):
    reasons = [
        "Не подходит роль",
        "Некорректный username",
        "Уже есть в группе",
        "Спам"
    ]
    builder = InlineKeyboardBuilder()
    for reason in reasons:
        builder.button(text=reason, callback_data=f"reject_reason_{application_id}_{reason}")
    builder.button(text="✏️ Другая причина", callback_data=f"reject_other_{application_id}")
    builder.adjust(1)
    return builder.as_markup()

def cancel_kb():
    builder = InlineKeyboardBuilder()
    builder.button(text="❌ Отмена", callback_data="cancel_reject")
    return builder.as_markup()