from aiogram.fsm.state import State, StatesGroup

class UserApplicationFSM(StatesGroup):
    waiting_for_role = State()
    waiting_for_contact = State()

class AdminRejectFSM(StatesGroup):
    waiting_for_reason = State()