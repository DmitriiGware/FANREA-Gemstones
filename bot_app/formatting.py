from __future__ import annotations

from html import escape
from typing import Any

from bot_app.db import User
from bot_app.orders import Order


STATUS_LABELS = {
    "new": "🆕 новый",
    "processing": "✅ принят в обработку",
    "shipped": "🚚 отправлен",
    "done": "🏁 завершен",
    "cancelled": "✖️ отменен",
}


PARAM_LABELS = {
    "origin": "💎 Происхождение",
    "shape": "🔷 Форма",
    "carat": "⚖️ Вес",
    "color_group": "🎨 Цвет",
    "shade": "🌈 Оттенок",
    "clarity": "🔍 Чистота",
    "quality": "✨ Огранка / полировка / симметрия",
}


def money_usd(value: float) -> str:
    return f"${value:,.0f}".replace(",", " ")


def money_rub(value: float) -> str:
    return f"{value:,.0f} ₽".replace(",", " ")


def format_params(params: dict[str, Any]) -> str:
    lines = []
    for key, label in PARAM_LABELS.items():
        if key in params:
            lines.append(f"<b>{label}:</b> {escape(str(params[key]))}")
    return "\n".join(lines)


def format_summary(
    params: dict[str, Any],
    price_usd: float,
    rate: float,
    price_rub: float,
    rate_source: str,
    in_stock: bool = True,
) -> str:
    stock_text = "✅ есть в наличии" if in_stock else "⏳ доступен под заказ 7-10 дней"
    return (
        "💎 <b>Проверьте параметры бриллианта</b>\n\n"
        f"{format_params(params)}\n\n"
        f"<b>Наличие:</b> {stock_text}\n"
        f"<b>💰 Ориентировочная стоимость:</b> {money_usd(price_usd)} "
        f"≈ {money_rub(price_rub)}\n"
        f"<b>🏦 Курс USD/RUB:</b> {rate:.4f} ({escape(rate_source)})\n\n"
        "Стоимость финально подтверждает менеджер."
    )


def format_order_for_admin(order: Order, user: User | None = None) -> str:
    username = f"@{order.username}" if order.username else "не указан"
    client_name = user.full_name if user else "клиент"
    return (
        f"🆕 <b>Новый заказ #{order.id}</b>\n\n"
        f"<b>👤 Клиент:</b> {escape(client_name)}\n"
        f"<b>💬 Telegram:</b> {escape(username)}\n"
        f"<b>📱 Телефон:</b> {escape(order.phone)}\n"
        f"<b>✉️ Email:</b> {escape(order.email)}\n\n"
        f"{format_params(order.params)}\n\n"
        f"<b>🚚 Адрес доставки:</b> {escape(order.address)}\n"
        f"<b>💰 Стоимость:</b> {money_usd(order.price_usd)} "
        f"≈ {money_rub(order.price_rub)}\n"
        f"<b>🏦 Курс:</b> {order.usd_rub_rate:.4f}\n"
        f"<b>📌 Статус:</b> {STATUS_LABELS.get(order.status, order.status)}"
    )


def format_order_for_client(order: Order) -> str:
    return (
        f"📦 <b>Заказ #{order.id}</b>\n"
        f"<b>📌 Статус:</b> {STATUS_LABELS.get(order.status, order.status)}\n"
        f"<b>💰 Стоимость:</b> {money_usd(order.price_usd)} "
        f"≈ {money_rub(order.price_rub)}\n"
        f"<b>🕒 Создан:</b> {escape(order.created_at)}\n\n"
        f"{format_params(order.params)}"
    )
