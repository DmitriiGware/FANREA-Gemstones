from __future__ import annotations

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)


ORIGINS = ["Lab Grown", "Natural"]
SHAPES = [
    "Круг",
    "Овал",
    "Груша",
    "Маркиз",
    "Принцесса",
    "Радиант",
    "Эмеральд",
    "Ашер",
    "Кушон",
    "Сердце",
]
CARATS = ["0.5 ct", "0.8 ct", "0.9 ct", "1.0 ct", "2.0 ct", "3.0 ct", "4.0 ct", "5.0 ct", "6.0 ct", "7.0 ct", "10.0 ct"]
COLOR_GROUPS = ["Бесцветные", "Желтые", "Розовые", "Голубые", "Зеленые", "Красные"]
SHADES = {
    "Бесцветные": ["D", "E", "F"],
    "Желтые": [
        "Fancy Light Yellow",
        "Fancy Yellow",
        "Fancy Intense Yellow",
        "Fancy Vivid Yellow",
        "Fancy Deep Yellow",
    ],
    "Розовые": [
        "Fancy Light Pink",
        "Fancy Pink",
        "Fancy Intense Pink",
        "Fancy Vivid Pink",
        "Fancy Deep Pink",
    ],
    "Голубые": [
        "Fancy Light Blue",
        "Fancy Blue",
        "Fancy Intense Blue",
        "Fancy Vivid Blue",
        "Fancy Deep Blue",
    ],
    "Зеленые": [
        "Fancy Light Green",
        "Fancy Green",
        "Fancy Intense Green",
        "Fancy Vivid Green",
        "Fancy Deep Green",
    ],
    "Красные": [
        "Fancy Light Red",
        "Fancy Red",
        "Fancy Intense Red",
        "Fancy Vivid Red",
        "Fancy Deep Red",
    ],
}
CLARITIES = ["IF", "VVS1", "VVS2", "VS1"]
QUALITIES = [
    "Исключительно Excellent",
    "Excellent или Very Good",
    "Very Good",
    "Good",
]


def inline_menu(rows: list[list[tuple[str, str]]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=text, callback_data=data) for text, data in row]
            for row in rows
        ]
    )


def consent_keyboard() -> InlineKeyboardMarkup:
    return inline_menu([[("✅ Согласен", "consent:yes")]])


def phone_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📱 Отправить телефон", request_contact=True)],
            [KeyboardButton(text="✍️ Ввести вручную")],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def main_menu() -> InlineKeyboardMarkup:
    return inline_menu(
        [
            [("💎 Подобрать бриллиант", "menu:select")],
            [("📦 Мои заказы", "menu:orders")],
            [("💬 Написать менеджеру", "support:start")],
            [("🔄 Начать заново", "menu:restart")],
        ]
    )


def options_keyboard(field: str, options: list[str], back_to: str | None = None) -> InlineKeyboardMarkup:
    rows = [[(_option_label(field, option), f"select:{field}:{option}")] for option in options]
    nav = []
    if back_to:
        nav.append(("← Назад", f"back:{back_to}"))
    nav.append(("🔄 Заново", "menu:restart"))
    rows.append(nav)
    return inline_menu(rows)


def summary_keyboard() -> InlineKeyboardMarkup:
    return inline_menu(
        [
            [("🛍 Оформить заказ", "order:start")],
            [("⚙️ Изменить параметры", "menu:select")],
            [("💬 Написать менеджеру", "support:start")],
            [("🔄 Начать заново", "menu:restart")],
        ]
    )


def no_stock_keyboard() -> InlineKeyboardMarkup:
    return inline_menu(
        [
            [("⏳ Оформить под заказ", "order:start")],
            [("⚙️ Изменить параметры", "menu:select")],
            [("💬 Написать менеджеру", "support:start")],
        ]
    )


def admin_order_keyboard(order_id: int) -> InlineKeyboardMarkup:
    return inline_menu(
        [
            [("✅ Принять в обработку", f"admin_status:{order_id}:processing")],
            [("🚚 Отправлено", f"admin_status:{order_id}:shipped")],
            [("🏁 Завершено", f"admin_status:{order_id}:done")],
            [("✖️ Отменить", f"admin_status:{order_id}:cancelled")],
        ]
    )


def admin_reply_keyboard(user_id: int) -> InlineKeyboardMarkup:
    return inline_menu([[("💬 Ответить клиенту", f"admin_reply:{user_id}")]])


def _option_label(field: str, option: str) -> str:
    icons = {
        "origin": {"Lab Grown": "🧪", "Natural": "⛰"},
        "shape": {},
        "carat": {},
        "color_group": {
            "Бесцветные": "",
            "Желтые": "",
            "Розовые": "",
            "Голубые": "",
            "Зеленые": "",
            "Красные": "",
        },
        "shade": {},
        "clarity": {},
        "quality": {},
    }
    icon = icons.get(field, {}).get(option)
    if field == "carat":
        icon = "⚖️"
    elif field == "clarity":
        icon = "🔍"
    elif field == "shade":
        icon = "🎨"
    elif field == "quality":
        icon = "✨"
    return f"{icon} {option}" if icon else option
