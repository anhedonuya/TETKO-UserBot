"""Dispatcher — обработчик входящих событий Telegram для TETKO."""
from __future__ import annotations

import logging
from typing import Any, Optional

from core.tetko.context import Context
from core.tetko.registry import Registry

log = logging.getLogger("TETKO.tetko.dispatcher")


class EventDispatcher:
    """Диспетчер команд, ватчеров и колбэков."""

    def __init__(
        self,
        registry: Registry,
        prefix: str = ".",
        context: Optional[Context] = None,
    ):
        self.registry = registry
        self.prefix = prefix
        self.context = context

    async def handle_message(self, client: Any, event: Any) -> None:
        text = getattr(event, "raw_text", "") or ""

        for module, watcher_func in self.registry.list_watchers():
            if getattr(event, "_tetko_handled", False):
                break
            try:
                await watcher_func(event)
            except Exception as e:
                log.exception(f"Ошибка ватчера в модуле {module.name}: {e}")

        if getattr(event, "_tetko_handled", False):
            return

        _admin_id = None
        if self.context is not None:
            _admin_id = getattr(self.context, "admin_id", None)
        _sender = getattr(event, "sender_id", None)
        _out = getattr(event, "out", False)
        if _out is False and _admin_id is not None and _sender != _admin_id:
            return

        if text.startswith(self.prefix):
            body = text[len(self.prefix):]
            parts = body.split(maxsplit=1)
            if parts:
                cmd_name = parts[0].lower()
                cmd_args = parts[1].split() if len(parts) > 1 else []

                command = self.registry.find_command(cmd_name)
                if command:
                    if command.only_for == "owner":
                        sender_id = getattr(event, "sender_id", None)
                        if self.context is None or not self.context.is_owner(sender_id):
                            try:
                                await event.edit("🚫 Эта команда только для владельца.")
                            except Exception:
                                pass
                            return

                    if command.rate_limit:
                        rl = command.rate_limit
                        kernel = getattr(client, "kernel", None)
                        _is_owner = (
                            self.context is not None
                            and self.context.is_owner(getattr(event, "sender_id", None))
                        )
                        if not (rl.get("ignore_owner", True) and _is_owner) and kernel is not None:
                            _ok = kernel.check_rate_limit(
                                command.name,
                                getattr(event, "sender_id", 0),
                                int(rl.get("count", 3)),
                                float(rl.get("seconds", 60.0)),
                            )
                            if not _ok:
                                try:
                                    await event.edit("⏳ Слишком часто. Подожди немного.")
                                except Exception:
                                    pass
                                return

                    try:
                        if hasattr(command.module, "client"):
                            try:
                                command.module.client = client
                            except Exception:
                                pass

                        await command.call(client, event, cmd_args)
                    except Exception as e:
                        log.exception(f"Ошибка выполнения команды .{cmd_name}")
                        try:
                            await event.edit(
                                f"❌ Ошибка в команде `.{cmd_name}`:\n`{e}`"
                            )
                        except Exception:
                            pass
                    return

    async def _callback_allowed(self, kernel: Any, event: Any) -> bool:
        sender = getattr(event, "sender_id", None)
        if sender is None:
            sender = getattr(getattr(event, "from_user", None), "id", None)
        try:
            sender = int(sender) if sender is not None else None
        except (ValueError, TypeError):
            sender = None
        if sender is None:
            return False

        cfg = getattr(kernel, "config", None) or {}
        owner = cfg.get("admin_id") or cfg.get("owner_id")
        if owner is not None:
            try:
                if int(owner) == sender:
                    return True
            except (ValueError, TypeError):
                pass

        im = getattr(kernel, "inline_manager", None)
        if im is None:
            return False
        try:
            return await im.is_allowed(sender, context=event)
        except Exception:
            return False

    async def handle_callback(self, client: Any, event: Any) -> None:
        """Обработка inline-кнопок (callback query).

        Приоритет:
          1. Временные хендлеры kernel.inline (make_button/form).
          2. Модульные @callback-хендлеры.
        """
        data = getattr(event, "data", b"") or b""
        if isinstance(data, bytes):
            data = data.decode("utf-8", errors="replace")

        kernel = getattr(client, "kernel", None)
        if kernel is not None and not await self._callback_allowed(kernel, event):
            try:
                await event.answer("🚫 Нет доступа", alert=True)
            except Exception:
                pass
            return

        if kernel is not None and hasattr(kernel, "inline"):
            h = kernel.inline.get_handler(data)
            if h is not None:
                func = h["func"]
                args = h["args"]
                try:
                    await func(event, *args)
                except Exception as e:
                    log.exception(f"Ошибка inline-хендлера: {e}")
                return

        for module, callback_func in self.registry.list_callbacks():
            try:
                await callback_func(event)
            except Exception as e:
                log.exception(f"Ошибка callback в модуле {module.name}: {e}")
