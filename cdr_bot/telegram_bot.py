"""Telegram layer (pyTelegramBotAPI): commands, file upload, access control."""

from __future__ import annotations

import html
import logging
import os
import tempfile
from datetime import datetime
from functools import wraps
from pathlib import Path

import telebot

from .config import Settings
from .formats import FORMATS, UnsupportedFile
from .parsing import format_duration
from .service import CdrService, NoData
from .whitelist import Whitelist

log = logging.getLogger(__name__)

MAX_FILE_BYTES = 20 * 1024 * 1024  # the Bot API cannot download more than this anyway


def _help_text(is_admin: bool) -> str:
    formats = "\n".join(f"  • {f.label}" for f in FORMATS)
    text = (
        "<b>CDR Analyzer</b>\n\n"
        "Отправьте файлы выгрузок звонков (CSV или XLSX), затем /report: "
        "получите Excel-отчёт по агентам.\n\n"
        f"Поддерживаемые форматы:\n{formats}\n\n"
        "/report - собрать отчёт по всем файлам\n"
        "/status - сколько файлов загружено\n"
        "/missing - id, которых нет в таблице соответствий\n"
        "/reload - перечитать таблицу соответствий\n"
        "/reset - удалить загруженные файлы\n"
        "/myid - узнать свой Telegram id"
    )
    if is_admin:
        text += "\n\n<b>Доступ (админ):</b>\n/wl - список\n/add id имя\n/del id"
    return text


def build_bot(settings: Settings, service: CdrService, whitelist: Whitelist) -> telebot.TeleBot:
    bot = telebot.TeleBot(settings.bot_token, parse_mode="HTML")

    def allowed_only(handler):
        @wraps(handler)
        def wrapper(message):
            if not whitelist.is_allowed(message.from_user.id):
                bot.reply_to(message, "Нет доступа. Свой id можно узнать командой /myid.")
                return None
            return handler(message)

        return wrapper

    def admin_only(handler):
        @wraps(handler)
        def wrapper(message):
            if not whitelist.is_admin(message.from_user.id):
                bot.reply_to(message, "Только для администраторов.")
                return None
            return handler(message)

        return wrapper

    @bot.message_handler(commands=["myid"])
    def my_id(message):
        username = message.from_user.username
        bot.reply_to(
            message,
            f"Ваш id: <code>{message.from_user.id}</code>\n"
            f"Username: {'@' + html.escape(username) if username else 'нет'}",
        )

    @bot.message_handler(commands=["start", "help"])
    @allowed_only
    def start(message):
        bot.reply_to(message, _help_text(whitelist.is_admin(message.from_user.id)))

    @bot.message_handler(commands=["reload"])
    @allowed_only
    def reload(message):
        try:
            mapping = service.reload_mapping()
        except Exception:
            log.exception("Could not load the mapping")
            bot.reply_to(message, "Не удалось загрузить таблицу соответствий, подробности в логе.")
            return
        text = f"Таблица загружена: агентов {len(mapping.agents)}."
        if mapping.conflicts:
            text += "\nКонфликты id:\n" + "\n".join(html.escape(c) for c in mapping.conflicts[:10])
        bot.reply_to(message, text)

    @bot.message_handler(commands=["status"])
    @allowed_only
    def status(message):
        uid = message.from_user.id
        bot.reply_to(
            message,
            f"Файлов: {service.file_count(uid)}, записей: {service.record_count(uid)}, "
            f"агентов в таблице: {len(service.mapping.agents)}",
        )

    @bot.message_handler(commands=["reset"])
    @allowed_only
    def reset(message):
        service.reset(message.from_user.id)
        bot.reply_to(message, "Файлы удалены. Можно загружать заново.")

    @bot.message_handler(commands=["missing"])
    @allowed_only
    def missing(message):
        try:
            summary = service.missing(message.from_user.id)
        except NoData:
            bot.reply_to(message, "Сначала отправьте файлы.")
            return
        if summary.empty:
            bot.reply_to(message, "Все id найдены в таблице соответствий.")
            return
        lines = [f"<b>Неизвестные id ({len(summary)}):</b>"]
        for _, row in summary.head(15).iterrows():
            lines.append(
                f"• <code>{html.escape(str(row['agent_id']))}</code> ({html.escape(row['source'])}): "
                f"{int(row['calls'])} зв., {format_duration(row['seconds'])}"
            )
        if len(summary) > 15:
            lines.append(f"... и ещё {len(summary) - 15}")
        lines.append("\nДобавьте их в таблицу соответствий и выполните /reload.")
        bot.reply_to(message, "\n".join(lines))

    @bot.message_handler(commands=["report"])
    @allowed_only
    def report(message):
        try:
            path = service.build_report(message.from_user.id)
        except NoData:
            bot.reply_to(message, "Сначала отправьте файлы.")
            return
        except Exception:
            log.exception("Report failed")
            bot.reply_to(message, "Не удалось собрать отчёт, подробности в логе.")
            return
        try:
            with open(path, "rb") as handle:
                bot.send_document(
                    message.chat.id, handle,
                    visible_file_name=f"CDR_{datetime.now():%Y%m%d_%H%M}.xlsx",
                    caption="Отчёт готов",
                )
        finally:
            os.remove(path)

    # ---- access list

    @bot.message_handler(commands=["wl"])
    @admin_only
    def wl_show(message):
        users = whitelist.users()
        if not users:
            bot.reply_to(message, "В списке никого нет, доступ только у администраторов.")
            return
        bot.reply_to(
            message,
            "<b>Доступ:</b>\n" + "\n".join(
                f"• <code>{uid}</code> {html.escape(name)}" for uid, name in users.items()
            ),
        )

    @bot.message_handler(commands=["add"])
    @admin_only
    def wl_add(message):
        parts = message.text.split(maxsplit=2)
        if len(parts) < 2 or not parts[1].lstrip("-").isdigit():
            bot.reply_to(message, "Формат: <code>/add 123456789 Имя</code>")
            return
        name = parts[2] if len(parts) > 2 else f"user {parts[1]}"
        whitelist.add(int(parts[1]), name)
        bot.reply_to(message, f"Добавлен: <code>{parts[1]}</code> ({html.escape(name)})")

    @bot.message_handler(commands=["del"])
    @admin_only
    def wl_del(message):
        parts = message.text.split()
        if len(parts) < 2 or not parts[1].lstrip("-").isdigit():
            bot.reply_to(message, "Формат: <code>/del 123456789</code>")
            return
        name = whitelist.remove(int(parts[1]))
        bot.reply_to(
            message,
            f"Удалён: <code>{parts[1]}</code> ({html.escape(name)})" if name else "Такого id нет в списке.",
        )

    # ---- files

    @bot.message_handler(content_types=["document"])
    @allowed_only
    def handle_document(message):
        document = message.document
        if document.file_size and document.file_size > MAX_FILE_BYTES:
            bot.reply_to(message, "Файл больше 20 МБ, Telegram не позволяет боту его скачать.")
            return
        if not service.mapping.agents:
            bot.reply_to(message, "Таблица соответствий пуста или не загружена. Выполните /reload.")
            return

        # Only the extension of the user's file name is used; never the name itself.
        suffix = Path(document.file_name or "").suffix.lower()
        status_message = bot.reply_to(message, "Обрабатываю...")
        local = None
        try:
            payload = bot.download_file(bot.get_file(document.file_id).file_path)
            with tempfile.NamedTemporaryFile(
                dir=service.settings.work_dir, suffix=suffix, delete=False
            ) as handle:
                handle.write(payload)
                local = Path(handle.name)

            summary = service.add_file(message.from_user.id, local, document.file_name or "file")
            lines = [
                f"<code>{html.escape(summary.filename)}</code>",
                f"Формат: {html.escape(summary.format_label)}",
                f"Агентов: {summary.agents}, звонков: {summary.calls}, "
                f"разговор: {format_duration(summary.seconds)}",
            ]
            if summary.unknown_ids:
                lines.append(f"Неизвестных id: {summary.unknown_ids} (см. /missing)")
            lines.append(f"Файлов загружено: {service.file_count(message.from_user.id)}. "
                         "Когда всё отправлено: /report")
            bot.edit_message_text("\n".join(lines), message.chat.id, status_message.message_id)
        except UnsupportedFile as exc:
            bot.edit_message_text(html.escape(str(exc)), message.chat.id, status_message.message_id)
        except Exception:
            log.exception("Could not process %r", document.file_name)
            bot.edit_message_text(
                "Не удалось обработать файл. Проверьте, что это выгрузка в поддерживаемом формате.",
                message.chat.id, status_message.message_id,
            )
        finally:
            if local and local.exists():
                local.unlink()

    return bot
