"""Loader — загрузчик модулей TETKO."""
from __future__ import annotations

import importlib.util
import logging
import sys
from pathlib import Path
from typing import Any, Optional

from core.tetko.exceptions import (
    ModuleLoadError,
    ModuleNotFoundError,
    ModuleValidationError,
)
from core.tetko import ui
from core.tetko.module import Module
from core.tetko.registry import Command, Registry
from core.tetko.mcub_compat import is_mcub_module, load_mcub_module

log = logging.getLogger("TETKO.tetko.loader")


class ModuleLoader:
    """Загрузчик модулей tetko-compat."""

    def __init__(self, registry: Registry, kernel: Optional[Any] = None):
        self.registry = registry
        self.kernel = kernel
        self.modules_dir = Path("modules")
        self.modules_dir.mkdir(parents=True, exist_ok=True)
        self.custom_dir = Path("modules_custom")
        self.custom_dir.mkdir(parents=True, exist_ok=True)

    async def load_module_from_file(self, file_path: str | Path) -> Module:
        """Загрузить модуль из .py файла (тетко или mcub)."""
        path = Path(file_path)
        log.debug("[LOG] loading %s", path)
        if not path.exists():
            raise ModuleNotFoundError(f"Файл {path} не найден")

        mod_name = path.stem

        try:
            _code = path.read_text(encoding="utf-8")
            if is_mcub_module(_code):
                return await load_mcub_module(self.kernel, path, mod_name)
        except Exception as e:
            log.warning(f"[loader] mcub-детект для {mod_name}: {e}")

        module_spec_name = f"core.lib.modules.{mod_name}"

        try:
            spec = importlib.util.spec_from_file_location(module_spec_name, path)
            if spec is None or spec.loader is None:
                raise ModuleLoadError(f"Не удалось создать spec для {path}")

            py_module = importlib.util.module_from_spec(spec)
            sys.modules[module_spec_name] = py_module
            spec.loader.exec_module(py_module)
        except Exception as e:
            log.error(f"Ошибка выполнения файла {path}: {e}")
            raise ModuleLoadError(f"Ошибка синтаксиса/выполнения {mod_name}: {e}") from e

        module_class = None
        for attr_name in dir(py_module):
            attr = getattr(py_module, attr_name)
            if (
                isinstance(attr, type)
                and issubclass(attr, Module)
                and attr is not Module
            ):
                module_class = attr
                break

        if not module_class:
            raise ModuleValidationError(
                f"В файле {path.name} не найден класс, унаследованный от Module"
            )

        required = getattr(module_class, "__compat__", None)
        if required:
            from core.tetko import __compat__ as kernel_compat
            from core.tetko.version_utils import check_compat
            if str(required).startswith("0.0.9.") and str(kernel_compat).startswith("0.9."):
                pass
            elif not check_compat(required, kernel_compat):
                raise ModuleValidationError(
                    f"Модуль {mod_name} требует tetko-compat >= {required}, "
                    f"а ядро предоставляет {kernel_compat}"
                )

        mod_instance = module_class(kernel=self.kernel)
        existing = self.registry.get_module(mod_instance.name)
        if existing is not None and existing is not mod_instance:
            try:
                await existing.on_unload()
            except Exception:
                pass
            self.registry.unregister_module(mod_instance.name)
        self.registry.register_module(mod_instance)
        log.info("[LOG] %s loaded: name=%r version=%r", mod_name,
                 getattr(mod_instance, "name", "?"),
                 getattr(mod_instance, "version", "?"))

        for attr_name in dir(mod_instance):
            attr = getattr(mod_instance, attr_name)

            cmd_meta = getattr(attr, "__tetko_command__", None)
            if cmd_meta:
                cmd = Command(
                    name=cmd_meta["name"],
                    func=attr,
                    module=mod_instance,
                    aliases=cmd_meta["aliases"],
                    doc=cmd_meta["doc"],
                    only_for=cmd_meta.get("only_for"),
                    rate_limit=cmd_meta.get("rate_limit"),
                    **cmd_meta["kwargs"],
                )
                self.registry.register_command(cmd)

            if hasattr(attr, "__tetko_watcher__"):
                self.registry.register_watcher(mod_instance, attr)

            if hasattr(attr, "__tetko_callback__"):
                self.registry.register_callback(mod_instance, attr)

            loop_meta = getattr(attr, "__tetko_loop__", None)
            if loop_meta:
                self.registry.register_loop(
                    mod_instance, attr, loop_meta["interval"]
                )

        try:
            await mod_instance.on_load()
        except Exception as e:
            log.error(f"Ошибка в on_load модуля {mod_instance.name}: {e}")

        return mod_instance


    async def unload_module(self, name: str) -> bool:
        """Выгрузить модуль по имени (класса) или по имени файла."""
        mod = self.registry.get_module(name)
        if not mod:
            for reg_name in list(self.registry._modules.keys()):
                if reg_name.lower() == name.lower() or reg_name.lower().replace(" ", "") == name.lower():
                    mod = self.registry.get_module(reg_name)
                    name = reg_name
                    break
        if not mod:
            return False

        try:
            await mod.on_unload()
        except Exception as e:
            log.error(f"Ошибка в on_unload модуля {name}: {e}")

        self.registry.unregister_module(name)

        full_name = f"tetko_user_modules.{name}"
        sys.modules.pop(full_name, None)

        log.info(f"🗑 Модуль {name} выгружен")
        return True

    async def load_all(self) -> int:
        """Загрузить модули из modules/ (системные) и modules_custom/ (пользовательские)."""
        count = 0
        ui.collect("Collecting system modules")
        for p in sorted(self.modules_dir.glob("*.py")):
            if p.name.startswith("_"):
                continue
            try:
                await self.load_module_from_file(p)
                ui.item("modules/" + p.name)
                count += 1
            except Exception as e:
                ui.item("modules/" + p.name + ": " + str(e), "err")
                log.error(f"Ошибка загрузки {p.name}: {e}")
        ui.collect("Collecting custom modules")
        for p in sorted(self.custom_dir.glob("*.py")):
            if p.name.startswith("_"):
                continue
            try:
                await self.load_module_from_file(p)
                ui.item("modules_custom/" + p.name)
                count += 1
            except Exception as e:
                ui.item("modules_custom/" + p.name + ": " + str(e), "err")
                log.error(f"Ошибка загрузки custom/{p.name}: {e}")
        return count
