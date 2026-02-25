import asyncio
import logging
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ReplyKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardRemove
)

# ==========================================
# CONFIGURATION
# ==========================================
# Replace with your actual bot token from @BotFather
BOT_TOKEN = "8041523570:AAHyO_I8WJmntV7Ukmarn0e-2c74USYzV2U"

# Replace with the chat ID of your admin group (usually starts with a minus sign, e.g., -100123456789)
ADMIN_GROUP_ID = "-1003801745673"

# Initialize Bot and Dispatcher
bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)
dp = Dispatcher()
router = Router()

# ==========================================
# FSM STATES
# ==========================================
class FeedbackFlow(StatesGroup):
    waiting_for_explanation = State()
    waiting_for_contact = State()
    waiting_for_student_name = State() # NEW STATE ADDED HERE

# ==========================================
# CONSTANTS & KEYBOARDS
# ==========================================
REASONS = {
    "reason_finance": "Moliyaviy holat",
    "reason_quality": "Ta'lim sifati",
    "reason_cafeteria": "Oshxona xizmati",
    "reason_transport": "Transport xizmati",
    "reason_dormitory": "Yotoqxona xizmati",
    "reason_staff": "O'qituvchi va xodimlar muomalasi",
    "reason_conflict": "Hal qilinmagan nizo",
    "reason_other": "Boshqa sabablar"
}

def get_reasons_keyboard() -> InlineKeyboardMarkup:
    """Generates the inline keyboard with withdrawal reasons."""
    keyboard = []
    for callback_data, text in REASONS.items():
        keyboard.append([InlineKeyboardButton(text=text, callback_data=callback_data)])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)

def get_contact_keyboard() -> ReplyKeyboardMarkup:
    """Generates the reply keyboard to request the user's phone number."""
    button = KeyboardButton(text="📱 Kontaktni yuborish", request_contact=True)
    return ReplyKeyboardMarkup(keyboard=[[button]], resize_keyboard=True, one_time_keyboard=True)

# ==========================================
# HANDLERS
# ==========================================

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    """Handles the /start command. Clears any existing state and shows reasons."""
    await state.clear()

    welcome_text = (
        "<b>Kelajak School Xususiy maktabi</b>ga xush kelibsiz.\n\n"
        "Iltimos, farzandingizni maktabimizdan olayotganingiz sababini ko'rsating. "
        "Sizning fikringiz maktabimizni rivojlantirish va kamchiliklarni to'g'rilashda yordam beradi."
    )

    await message.answer(welcome_text, reply_markup=get_reasons_keyboard())

@router.callback_query(F.data.startswith("reason_"))
async def process_reason_selection(callback: CallbackQuery, state: FSMContext):
    """Captures the selected reason and prompts for a detailed explanation."""
    selected_reason_text = REASONS.get(callback.data)

    # Save the selected reason in FSM memory
    await state.update_data(reason=selected_reason_text)

    # Transition to the next state
    await state.set_state(FeedbackFlow.waiting_for_explanation)

    await callback.message.answer(
        f"Siz <b>«{selected_reason_text}»</b> sababini tanladingiz.\n\n"
        f"Iltimos, ushbu sababni batafsil tushuntirib yozing:"
    )
    await callback.answer() # Close the loading state on the button

@router.message(StateFilter(FeedbackFlow.waiting_for_explanation), F.text)
async def process_explanation(message: Message, state: FSMContext):
    """Captures the text explanation and prompts for the phone number."""
    explanation = message.text.strip()

    # Basic validation to ensure they didn't just send a space
    if len(explanation) < 3:
        await message.answer("Iltimos, sababni batafsilroq yozib yuboring.")
        return

    # Save explanation to FSM memory
    await state.update_data(explanation=explanation)

    # Transition to the next state
    await state.set_state(FeedbackFlow.waiting_for_contact)

    await message.answer(
        "Rahmat! Endi siz bilan bog'lanishimiz uchun telefon raqamingizni yuboring.\n"
        "Buning uchun pastdagi <b>«📱 Kontaktni yuborish»</b> tugmasini bosing.",
        reply_markup=get_contact_keyboard()
    )

@router.message(StateFilter(FeedbackFlow.waiting_for_explanation))
async def invalid_explanation(message: Message):
    """Fallback if user sends a photo/sticker instead of text."""
    await message.answer("Iltimos, izohingizni matn ko'rinishida yozib yuboring.")

@router.message(StateFilter(FeedbackFlow.waiting_for_contact), F.contact)
async def process_contact(message: Message, state: FSMContext):
    """Captures the contact, saves it, and asks for the student's name."""
    phone_number = message.contact.phone_number

    # Add a plus sign if it doesn't have one
    if not phone_number.startswith("+"):
        phone_number = f"+{phone_number}"

    # Save phone number to FSM memory
    await state.update_data(phone_number=phone_number)

    # Transition to the next state (waiting for student name)
    await state.set_state(FeedbackFlow.waiting_for_student_name)

    await message.answer(
        "Qabul qilindi! Endi, iltimos, farzandingizning (o'quvchining) ism va familiyasini yozib yuboring:",
        reply_markup=ReplyKeyboardRemove() # Remove the contact button
    )

@router.message(StateFilter(FeedbackFlow.waiting_for_contact))
async def invalid_contact(message: Message):
    """Fallback if the user types something instead of sharing contact."""
    await message.answer(
        "Iltimos, telefon raqamingizni yuborish uchun pastdagi "
        "<b>«📱 Kontaktni yuborish»</b> tugmasidan foydalaning."
    )

@router.message(StateFilter(FeedbackFlow.waiting_for_student_name), F.text)
async def process_student_name(message: Message, state: FSMContext):
    """Captures the student name, formats the report, sends it to admins, and finishes."""
    student_name = message.text.strip()

    # Retrieve all saved data from the state
    user_data = await state.get_data()
    reason = user_data.get("reason")
    explanation = user_data.get("explanation")
    phone_number = user_data.get("phone_number")

    # Format the message for the admin group
    admin_report = (
        f"📌 <b>Yangi o'quvchi ketish hisoboti</b>\n\n"
        f"🎓 <b>O'quvchi:</b> {student_name}\n"
        f"👤 <b>Ota-onaning raqami:</b> {phone_number}\n"
        f"📂 <b>Tanlangan sabab:</b> {reason}\n\n"
        f"📝 <b>Izoh:</b>\n{explanation}"
    )

    try:
        # Send data to the Admin Group
        await bot.send_message(chat_id=ADMIN_GROUP_ID, text=admin_report)

        # Send confirmation to the parent
        await message.answer(
            "Fikringiz uchun rahmat! So'rovingiz qabul qilindi. "
            "Kelajak School ma'muriyati tez orada siz bilan bog'lanishi mumkin."
        )
    except Exception as e:
        logging.error(f"Failed to send message to admin group: {e}")
        await message.answer(
            "Kechirasiz, tizimda xatolik yuz berdi. Iltimos, keyinroq qayta urinib ko'ring."
        )
    finally:
        # Clear the FSM state
        await state.clear()

@router.message(StateFilter(FeedbackFlow.waiting_for_student_name))
async def invalid_student_name(message: Message):
    """Fallback if the user sends a photo/sticker instead of text for the name."""
    await message.answer("Iltimos, o'quvchining ismini matn ko'rinishida yozib yuboring.")

# ==========================================
# MAIN ENTRY POINT
# ==========================================
async def main():
    logging.basicConfig(level=logging.INFO)
    dp.include_router(router)

    # Drop pending updates so the bot doesn't spam old requests upon restart
    await bot.delete_webhook(drop_pending_updates=True)

    print("Bot is running...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())