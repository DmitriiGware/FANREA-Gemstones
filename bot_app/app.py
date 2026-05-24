from __future__ import annotations

import asyncio
import re
from html import escape
from typing import Any

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove

from bot_app.config import Config, get_config
from bot_app.db import Database
from bot_app.formatting import (
    STATUS_LABELS,
    format_order_for_admin,
    format_order_for_client,
    format_params,
    format_summary,
)
from bot_app.inventory import StubInventory
from bot_app.keyboards import (
    CARATS,
    CLARITIES,
    COLOR_GROUPS,
    ORIGINS,
    QUALITIES,
    SHADES,
    SHAPES,
    admin_order_keyboard,
    admin_reply_keyboard,
    consent_keyboard,
    main_menu,
    no_stock_keyboard,
    options_keyboard,
    phone_keyboard,
    summary_keyboard,
)
from bot_app.rates import RateProvider
from bot_app.orders import InMemoryOrderStore, Order


class Registration(StatesGroup):
    phone = State()
    email = State()


class Selection(StatesGroup):
    origin = State()
    shape = State()
    carat = State()
    color_group = State()
    shade = State()
    clarity = State()
    quality = State()
    address = State()


class Support(StatesGroup):
    user_message = State()
    admin_reply = State()


router = Router()
db: Database
order_store: InMemoryOrderStore
inventory: StubInventory
rates: RateProvider
config: Config


def is_admin(user_id: int) -> bool:
    return user_id in config.admin_ids


async def replace_message(message: Message, text: str, reply_markup: Any = None) -> None:
    try:
        await message.edit_text(text, reply_markup=reply_markup)
    except TelegramBadRequest as exc:
        if "message is not modified" in str(exc):
            return
        await message.answer(text, reply_markup=reply_markup)


async def show_main_menu(message: Message) -> None:
    await message.answer(
        "💎 <b>Главное меню FANREA Jewelry</b>\n\n"
        "Выберите действие:",
        reply_markup=main_menu(),
    )


@router.message(CommandStart())
async def start(message: Message, state: FSMContext) -> None:
    await state.clear()
    user = db.get_user(message.from_user.id)
    if user:
        await message.answer(
            f"С возвращением, {escape(user.full_name)}.",
        )
        await show_main_menu(message)
        return

    await message.answer(
        "💎 <b>Здравствуйте!</b>\n\n"
        "Я помогу подобрать бриллиант FANREA Jewelry и передам заказ менеджеру.\n\n"
        "🔐 Перед началом подтвердите согласие на обработку персональных данных.",
        reply_markup=consent_keyboard(),
    )


@router.callback_query(F.data == "consent:yes")
async def consent(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(Registration.phone)
    await replace_message(callback.message, "✅ Согласие принято.")
    await callback.message.answer(
        "📱 Отправьте контакт кнопкой ниже или введите телефон вручную.",
        reply_markup=phone_keyboard(),
    )
    await callback.answer()


@router.message(Registration.phone, F.contact)
async def phone_from_contact(message: Message, state: FSMContext) -> None:
    await state.update_data(phone=message.contact.phone_number)
    await state.set_state(Registration.email)
    await message.answer(
        "✉️ Теперь введите email.",
        reply_markup=ReplyKeyboardRemove(),
    )


@router.message(Registration.phone)
async def phone_from_text(message: Message, state: FSMContext) -> None:
    if (message.text or "").endswith("Ввести вручную"):
        await message.answer("✍️ Введите телефон в формате +79991234567.")
        return
    phone = (message.text or "").strip()
    if not re.fullmatch(r"\+?\d[\d\s().-]{6,20}", phone):
        await message.answer("⚠️ Похоже, телефон введен некорректно. Попробуйте еще раз.")
        return
    await state.update_data(phone=phone)
    await state.set_state(Registration.email)
    await message.answer(
        "✉️ Теперь введите email.",
        reply_markup=ReplyKeyboardRemove(),
    )


@router.message(Registration.email)
async def email_from_text(message: Message, state: FSMContext) -> None:
    email = (message.text or "").strip()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        await message.answer("⚠️ Похоже, email введен некорректно. Попробуйте еще раз.")
        return

    data = await state.get_data()
    db.upsert_user(
        tg_id=message.from_user.id,
        username=message.from_user.username,
        full_name=message.from_user.full_name,
        phone=data["phone"],
        email=email,
    )
    await state.clear()
    await message.answer("✅ Спасибо, регистрация завершена.")
    await show_main_menu(message)


@router.callback_query(F.data == "menu:select")
async def start_selection(callback: CallbackQuery, state: FSMContext) -> None:
    if not db.get_user(callback.from_user.id):
        await replace_message(callback.message, "🔐 Сначала пройдите регистрацию через /start.")
        await callback.answer()
        return

    await state.set_state(Selection.origin)
    await state.update_data(selection={})
    await show_step(callback.message, state, "origin")
    await callback.answer()


@router.callback_query(F.data == "menu:orders")
async def my_orders(callback: CallbackQuery) -> None:
    orders = order_store.list_user_orders(callback.from_user.id)
    if not orders:
        await replace_message(
            callback.message,
            "📦 <b>Мои заказы</b>\n\nУ вас пока нет заказов.",
            reply_markup=main_menu(),
        )
    else:
        text = "📦 <b>Мои заказы</b>\n\n" + "\n\n".join(format_order_for_client(order) for order in orders)
        await replace_message(callback.message, text, reply_markup=main_menu())
    await callback.answer()


@router.callback_query(F.data == "menu:restart")
async def restart(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await replace_message(
        callback.message,
        "🔄 <b>Начали заново.</b>\n\nВыберите действие:",
        reply_markup=main_menu(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("back:"))
async def go_back(callback: CallbackQuery, state: FSMContext) -> None:
    target = callback.data.split(":", 1)[1]
    await show_step(callback.message, state, target)
    await callback.answer()


@router.callback_query(F.data.startswith("select:"))
async def select_option(callback: CallbackQuery, state: FSMContext) -> None:
    _, field, value = callback.data.split(":", 2)
    data = await state.get_data()
    selection: dict[str, Any] = data.get("selection", {})
    selection[field] = value
    await state.update_data(selection=selection)

    next_step = {
        "origin": "shape",
        "shape": "carat",
        "carat": "color_group",
        "color_group": "shade",
        "shade": "clarity",
        "clarity": "quality",
        "quality": "summary",
    }[field]

    await show_step(callback.message, state, next_step)
    await callback.answer()


async def show_step(message: Message, state: FSMContext, step: str) -> None:
    state_by_step = {
        "origin": Selection.origin,
        "shape": Selection.shape,
        "carat": Selection.carat,
        "color_group": Selection.color_group,
        "shade": Selection.shade,
        "clarity": Selection.clarity,
        "quality": Selection.quality,
    }
    if step in state_by_step:
        await state.set_state(state_by_step[step])

    data = await state.get_data()
    selection: dict[str, Any] = data.get("selection", {})

    if step == "origin":
        await replace_message(
            message,
            "💎 <b>Шаг 1 из 7</b>\n\nВыберите происхождение бриллианта.",
            reply_markup=options_keyboard("origin", ORIGINS),
        )
    elif step == "shape":
        await replace_message(
            message,
            "🔷 <b>Шаг 2 из 7</b>\n\nВыберите форму бриллианта.",
            reply_markup=options_keyboard("shape", SHAPES, "origin"),
        )
    elif step == "carat":
        await replace_message(
            message,
            "⚖️ <b>Шаг 3 из 7</b>\n\nВыберите вес бриллианта.",
            reply_markup=options_keyboard("carat", CARATS, "shape"),
        )
    elif step == "color_group":
        await replace_message(
            message,
            "🎨 <b>Шаг 4 из 7</b>\n\nВыберите цвет бриллианта.",
            reply_markup=options_keyboard("color_group", COLOR_GROUPS, "carat"),
        )
    elif step == "shade":
        color_group = selection.get("color_group", "Бесцветные")
        await replace_message(
            message,
            f"🌈 <b>Шаг 5 из 7</b>\n\nЦвет: <b>{escape(color_group)}</b>\nВыберите оттенок бриллианта.",
            reply_markup=options_keyboard("shade", SHADES[color_group], "color_group"),
        )
    elif step == "clarity":
        await replace_message(
            message,
            "🔍 <b>Шаг 6 из 7</b>\n\nВыберите степень чистоты.",
            reply_markup=options_keyboard("clarity", CLARITIES, "shade"),
        )
    elif step == "quality":
        await replace_message(
            message,
            "✨ <b>Шаг 7 из 7</b>\n\nВыберите качество огранки, полировки и симметрии.",
            reply_markup=options_keyboard("quality", QUALITIES, "clarity"),
        )
    elif step == "summary":
        await show_summary(message, state)


async def show_summary(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    selection: dict[str, Any] = data["selection"]
    result = await inventory.find_diamond(selection)
    rate = await rates.get_usd_rub()
    price_rub = result.price_usd * rate.value
    await state.update_data(
        inventory={"in_stock": result.in_stock, "price_usd": result.price_usd},
        rate={"value": rate.value, "source": rate.source},
    )

    keyboard = summary_keyboard() if result.in_stock else no_stock_keyboard()
    await replace_message(
        message,
        format_summary(
            selection,
            result.price_usd,
            rate.value,
            price_rub,
            rate.source,
            result.in_stock,
        ),
        reply_markup=keyboard,
    )


@router.callback_query(F.data == "order:start")
async def order_start(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    if "selection" not in data:
        await replace_message(callback.message, "💎 Сначала выберите параметры бриллианта.")
        await callback.answer()
        return
    await state.set_state(Selection.address)
    await replace_message(
        callback.message,
        "🚚 <b>Доставка</b>\n\nДля оформления заказа введите адрес доставки одним сообщением.",
    )
    await callback.answer()


@router.message(Selection.address)
async def create_order(message: Message, state: FSMContext, bot: Bot) -> None:
    address = (message.text or "").strip()
    if len(address) < 8:
        await message.answer("⚠️ Введите адрес подробнее: город, улица, дом, квартира или офис.")
        return

    user = db.get_user(message.from_user.id)
    if not user:
        await message.answer("🔐 Сначала пройдите регистрацию через /start.")
        await state.clear()
        return

    data = await state.get_data()
    selection = data["selection"]
    inv = data.get("inventory") or {"price_usd": 100.0}
    rate = data.get("rate") or {"value": config.default_usd_rub_rate}
    price_usd = float(inv["price_usd"])
    usd_rub_rate = float(rate["value"])
    order = order_store.create_order(
        user=user,
        params=selection,
        price_usd=price_usd,
        usd_rub_rate=usd_rub_rate,
        price_rub=price_usd * usd_rub_rate,
        address=address,
    )
    await state.clear()

    await message.answer(
        "💎 <b>Спасибо, что выбираете FANREA Jewelry.</b>\n\n"
        "✅ Заказ сформирован и отправлен менеджеру.\n"
        "Если есть вопросы, нажмите кнопку «Написать менеджеру».",
        reply_markup=main_menu(),
    )
    await notify_admins_about_order(bot, order)


async def notify_admins_about_order(bot: Bot, order: Order) -> None:
    user = db.get_user(order.user_id)
    if not config.admin_ids:
        return
    for admin_id in config.admin_ids:
        await bot.send_message(
            admin_id,
            format_order_for_admin(order, user),
            reply_markup=admin_order_keyboard(order.id),
        )


@router.callback_query(F.data.startswith("admin_status:"))
async def admin_status(callback: CallbackQuery, bot: Bot) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Недостаточно прав.", show_alert=True)
        return

    _, order_id_raw, status = callback.data.split(":", 2)
    order = order_store.update_order_status(int(order_id_raw), status)
    if not order:
        await callback.answer("Заказ не найден.", show_alert=True)
        return

    await callback.message.edit_text(
        format_order_for_admin(order, db.get_user(order.user_id)),
        reply_markup=admin_order_keyboard(order.id),
    )
    await bot.send_message(
        order.user_id,
        f"📦 Статус заказа #{order.id}: {STATUS_LABELS.get(order.status, order.status)}.",
    )
    await callback.answer("✅ Статус обновлен.")


@router.callback_query(F.data == "support:start")
async def support_start(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(Support.user_message)
    await replace_message(
        callback.message,
        "💬 <b>Связь с менеджером</b>\n\nНапишите вопрос одним сообщением. Менеджер ответит здесь же.",
    )
    await callback.answer()


@router.message(Support.user_message)
async def support_user_message(message: Message, state: FSMContext, bot: Bot) -> None:
    text = (message.text or "").strip()
    if not text:
        await message.answer("💬 Пришлите текстовое сообщение.")
        return
    user = db.get_user(message.from_user.id)
    profile = ""
    if user:
        profile = f"\n📱 Телефон: {escape(user.phone)}\n✉️ Email: {escape(user.email)}"
    admin_text = (
        "💬 <b>Вопрос менеджеру</b>\n\n"
        f"👤 Клиент: {escape(message.from_user.full_name)}\n"
        f"Telegram ID: <code>{message.from_user.id}</code>{profile}\n\n"
        f"{escape(text)}"
    )
    for admin_id in config.admin_ids:
        await bot.send_message(
            admin_id,
            admin_text,
            reply_markup=admin_reply_keyboard(message.from_user.id),
        )
    await state.clear()
    await message.answer("✅ Сообщение отправлено менеджеру. Он ответит в ближайшее время.", reply_markup=main_menu())


@router.callback_query(F.data.startswith("admin_reply:"))
async def admin_reply_start(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Недостаточно прав.", show_alert=True)
        return
    user_id = int(callback.data.split(":", 1)[1])
    await state.set_state(Support.admin_reply)
    await state.update_data(reply_to_user_id=user_id)
    await callback.message.answer("💬 Введите ответ клиенту.")
    await callback.answer()


@router.message(Support.admin_reply)
async def admin_reply_send(message: Message, state: FSMContext, bot: Bot) -> None:
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Недостаточно прав.")
        await state.clear()
        return
    data = await state.get_data()
    user_id = int(data["reply_to_user_id"])
    text = (message.text or "").strip()
    if not text:
        await message.answer("💬 Введите текст ответа.")
        return
    await bot.send_message(user_id, f"💬 <b>Ответ менеджера FANREA Jewelry:</b>\n\n{escape(text)}")
    await state.clear()
    await message.answer("✅ Ответ отправлен клиенту.")


@router.message(Command("orders"))
async def admin_orders(message: Message) -> None:
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Недостаточно прав.")
        return
    orders = order_store.list_recent_orders(10)
    if not orders:
        await message.answer("📦 Заказов пока нет.")
        return
    await message.answer("\n\n".join(format_order_for_client(order) for order in orders))


@router.message(Command("order"))
async def admin_order(message: Message) -> None:
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Недостаточно прав.")
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("ℹ️ Используйте формат: /order 1")
        return
    order = order_store.get_order(int(parts[1]))
    if not order:
        await message.answer("⚠️ Заказ не найден.")
        return
    await message.answer(
        format_order_for_admin(order, db.get_user(order.user_id)),
        reply_markup=admin_order_keyboard(order.id),
    )


@router.message(Command("inventory_status"))
async def inventory_status(message: Message) -> None:
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Недостаточно прав.")
        return
    await message.answer(
        "💎 Сейчас подключена заглушка наличия: любой бриллиант считается доступным, цена $100."
    )


@router.message(Command("menu"))
async def menu_command(message: Message) -> None:
    await show_main_menu(message)


@router.message(Command("help"))
async def help_command(message: Message) -> None:
    await message.answer(
        "💎 <b>Помощь FANREA Jewelry</b>\n\n"
        "Я помогу подобрать бриллиант по параметрам и оформить заявку менеджеру.\n\n"
        "<b>Что можно сделать:</b>\n"
        "🔐 /start - регистрация или перезапуск бота\n"
        "🏠 /menu - открыть главное меню\n"
        "💎 Подобрать бриллиант - пройти подбор по характеристикам\n"
        "📦 Мои заказы - посмотреть последние заявки\n"
        "💬 Написать менеджеру - отправить вопрос, менеджер ответит здесь же\n\n"
        "📌 После оформления заказа менеджер сможет менять статус, а я пришлю уведомление.",
        reply_markup=main_menu(),
    )


@router.message()
async def fallback(message: Message) -> None:
    if db.get_user(message.from_user.id):
        await show_main_menu(message)
    else:
        await message.answer("🔐 Начните с команды /start.")


async def main() -> None:
    global db, order_store, inventory, rates, config
    config = get_config()
    db = Database(config.db_path)
    db.init()
    order_store = InMemoryOrderStore()
    inventory = StubInventory()
    rates = RateProvider(
        default_rate=config.default_usd_rub_rate,
        sber_rate_url=config.sber_rate_url,
        manual_sber_rate=config.sber_usd_rub_rate,
    )

    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dispatcher = Dispatcher()
    dispatcher.include_router(router)
    await dispatcher.start_polling(bot)


def run() -> None:
    asyncio.run(main())
