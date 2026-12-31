from __future__ import annotations

import asyncio
import os
import re
import sys
from pathlib import Path

from core.tetko import Module, command, shell

try:
    import aiohttp
    _HAS_AIOHTTP = True
except Exception:
    aiohttp = None
    _HAS_AIOHTTP = False


MODULES_DIR = "modules_custom"
_MOD_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")
_PIP_PKG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-\[\],=<>!~]*$")


def _safe_module_path(name: str) -> tuple[str, str] | tuple[None, None]:
    clean = str(name or "").strip()
    if clean.endswith(".py"):
        clean = clean[:-3]
    if not _MOD_NAME_RE.fullmatch(clean):
        return None, None
    base = Path(MODULES_DIR).resolve()
    target = (base / f"{clean}.py").resolve()
    if target.parent != base:
        return None, None
    return clean, str(target)


def _esc(text):
    if text is None:
        return "-"
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Loader(Module):
    name = "Loader"
    __compat__ = "0.0.9.0"
    version = "1.5.0"
    author = "@anhedonuya & @flexownerAL"
    description = "Dynamic module loader"
    config = {"auto_install_reqs": False}

    async def _install_requirements(self, code, event):
        m = re.search(r"#\s*(?:req|requirements|pip):\s*(.+)", code, re.IGNORECASE)
        if not m:
            return
        raw_pkgs = m.group(1).strip().split()
        pkgs = [p for p in raw_pkgs if _PIP_PKG_RE.fullmatch(p)]
        if not pkgs:
            return
        await event.edit(
            shell.wrap(["pip install " + " ".join(pkgs)],
                       cmd="pip", running=True, trailing=False),
            parse_mode="html",
        )
        proc = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "pip", "install", *pkgs,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        await proc.communicate()

    def _extract_meta(self, code):
        meta = {}

        def grab(pat):
            m = re.search(pat, code, re.MULTILINE)
            return m.group(1).strip() if m else None

        meta["name"] = grab(r'^\s*name\s*=\s*["\']([^"\']+)["\']')
        meta["version"] = grab(r'^\s*version\s*=\s*["\']([^"\']+)["\']')
        meta["author"] = grab(r'^\s*author\s*=\s*["\']([^"\']+)["\']')
        desc = grab(r'^\s*description\s*=\s*["\']([^"\']+)["\']')
        if desc:
            meta["description"] = desc
        else:
            ru = grab(r'^\s*description\s*=\s*\{[^}]*["\']ru["\']\s*:\s*["\']([^"\']+)["\']')
            en = grab(r'^\s*description\s*=\s*\{[^}]*["\']en["\']\s*:\s*["\']([^"\']+)["\']')
            meta["description"] = ru or en or "-"
        return meta

    @command("load", aliases=["dlmod"], only_for="owner")
    async def cmd_load(self, event, args):
        loader = getattr(self.client, "loader", None)
        reply = await event.get_reply_message()
        url_arg = args[0] if args else None

        os.makedirs(MODULES_DIR, exist_ok=True)

        mod_name = None
        code_content = None
        file_path = None

        if reply and reply.media and hasattr(reply.media, "document"):
            doc = reply.media.document
            file_name = next(
                (getattr(a, "file_name", None) for a in doc.attributes if hasattr(a, "file_name")),
                None,
            )
            if file_name and file_name.endswith(".py"):
                await event.edit(
                    shell.wrap(["tg download " + file_name],
                               cmd="load", running=True, trailing=False),
                    parse_mode="html",
                )
                tmp_dir = os.path.join(MODULES_DIR, ".tmp")
                os.makedirs(tmp_dir, exist_ok=True)
                tmp_path = await self.client.download_media(reply, file=tmp_dir)
                with open(tmp_path, "r", encoding="utf-8") as f:
                    code_content = f.read()
                mod_name, file_path = _safe_module_path(os.path.splitext(file_name)[0])
                if not file_path:
                    await event.edit(shell.wrap(["invalid module name"], cmd="load", trailing=True), parse_mode="html")
                    return
                if os.path.abspath(tmp_path) != os.path.abspath(file_path):
                    os.replace(tmp_path, file_path)
            else:
                await event.edit(shell.wrap(["file must be .py"], cmd="load", trailing=True), parse_mode="html")
                return
        elif url_arg and url_arg.strip().startswith("http"):
            url = url_arg.strip()
            if "github.com" in url and "raw.githubusercontent.com" not in url:
                url = url.replace("github.com", "raw.githubusercontent.com").replace("/blob/", "/")
            if not _HAS_AIOHTTP:
                await event.edit(shell.wrap(["aiohttp not installed"], cmd="load", trailing=True), parse_mode="html")
                return
            await event.edit(
                shell.wrap(["wget " + url[:80]], cmd="load", running=True, trailing=False),
                parse_mode="html",
            )
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(url) as resp:
                        if resp.status != 200:
                            await event.edit(shell.wrap(["http " + str(resp.status)], cmd="load", trailing=True), parse_mode="html")
                            return
                        code_content = await resp.text()
                        raw_name = url.split("/")[-1].split("?")[0]
                        mod_name, file_path = _safe_module_path(raw_name)
                        if not file_path:
                            await event.edit(shell.wrap(["invalid module name"], cmd="load", trailing=True), parse_mode="html")
                            return
                        with open(file_path, "w", encoding="utf-8") as f:
                            f.write(code_content)
            except Exception as e:
                await event.edit(shell.wrap(["fetch failed: " + _esc(e)], cmd="load", trailing=True), parse_mode="html")
                return
        else:
            await event.edit(shell.wrap(["reply to .py or pass url"], cmd="load", trailing=True), parse_mode="html")
            return

        if code_content and self.cfg.get("auto_install_reqs"):
            await self._install_requirements(code_content, event)

        if not (loader and hasattr(loader, "load_module_from_file")):
            await event.edit(
                shell.wrap(["saved " + MODULES_DIR + "/" + mod_name + ".py (restart required)"],
                           cmd="load", trailing=True),
                parse_mode="html",
            )
            return

        try:
            await loader.load_module_from_file(Path(file_path))
            meta = self._extract_meta(code_content or "")
            shown_name = meta.get("name") or mod_name
            shown_desc = meta.get("description") or "-"
            shown_author = meta.get("author") or "-"
            shown_version = meta.get("version") or "-"
            prefix = getattr(self.kernel, "prefix", ".") or "."
            cmds = []
            for cmd in self.kernel.registry._commands.values():
                try:
                    if getattr(cmd.module, "name", "") == shown_name:
                        cmds.append(prefix + cmd.name)
                except Exception:
                    pass
            cmds_text = " ".join(sorted(set(cmds))) or "-"
            lines = [
                "installed: " + _esc(shown_name) + " v" + _esc(shown_version),
                "author   : " + _esc(shown_author),
                "info     : " + _esc(shown_desc),
                "cmds     : " + _esc(cmds_text),
            ]
            await event.edit(shell.wrap(lines, cmd="load", trailing=True), parse_mode="html")
        except Exception as e:
            self.log.exception("load init failed " + str(mod_name))
            try:
                if file_path and os.path.exists(file_path):
                    os.remove(file_path)
            except Exception:
                pass
            await event.edit(
                shell.wrap(["install failed: " + _esc(e)], cmd="load", trailing=True),
                parse_mode="html",
            )

    @command("unload", only_for="owner")
    async def cmd_unload(self, event, args):
        loader = getattr(self.client, "loader", None)
        if not args:
            await event.edit(shell.wrap(["usage: .unload <name>"], cmd="unload", trailing=True), parse_mode="html")
            return
        name, path = _safe_module_path(args[0])
        if not path:
            await event.edit(shell.wrap(["invalid module name"], cmd="unload", trailing=True), parse_mode="html")
            return
        if loader and hasattr(loader, "unload_module"):
            await loader.unload_module(name)
        if os.path.exists(path):
            os.remove(path)
        await event.edit(shell.wrap(["removed " + _esc(name)], cmd="unload", trailing=True), parse_mode="html")

    @command("unlm", aliases=["getmod", "sendmod"], only_for="owner")
    async def cmd_unlm(self, event, args):
        if not args:
            if not os.path.isdir(MODULES_DIR):
                await event.edit(shell.wrap(["empty"], cmd="unlm", trailing=True), parse_mode="html")
                return
            installed = sorted(
                f[:-3] for f in os.listdir(MODULES_DIR)
                if f.endswith(".py") and not f.startswith("_")
            )
            if not installed:
                await event.edit(shell.wrap(["empty"], cmd="unlm", trailing=True), parse_mode="html")
                return
            lines = ["mods: " + str(len(installed)), ""] + ["  " + n for n in installed]
            await event.edit(shell.wrap(lines, cmd="unlm", trailing=True), parse_mode="html")
            return
        name, path = _safe_module_path(args[0])
        if not path:
            await event.edit(shell.wrap(["invalid module name"], cmd="unlm", trailing=True), parse_mode="html")
            return
        if not os.path.exists(path):
            await event.edit(shell.wrap([name + " not found"], cmd="unlm", trailing=True), parse_mode="html")
            return
        try:
            size = os.path.getsize(path)
            await self.client.send_file(
                event.chat_id,
                file=path,
                caption=shell.wrap([name + ".py (" + str(size) + " b)"], cmd="unlm", trailing=False),
                parse_mode="html",
                reply_to=getattr(event, "reply_to_msg_id", None),
            )
            try:
                await event.delete()
            except Exception:
                pass
        except Exception as e:
            await event.edit(shell.wrap(["send failed: " + _esc(e)], cmd="unlm", trailing=True), parse_mode="html")

    @command("um", only_for="owner")
    async def cmd_um(self, event, args):
        import os as _os

        def _list():
            if not _os.path.isdir(MODULES_DIR):
                return []
            return sorted(
                f[:-3] for f in _os.listdir(MODULES_DIR)
                if f.endswith(".py") and not f.startswith("_")
            )

        if not args:
            installed = _list()
            if not installed:
                await event.edit(shell.wrap(["empty"], cmd="um", trailing=True), parse_mode="html")
                return
            lines = ["mods: " + str(len(installed)), ""] + ["  " + n for n in installed]
            await event.edit(shell.wrap(lines, cmd="um", trailing=True), parse_mode="html")
            return
        name, path = _safe_module_path(args[0])
        if not path:
            await event.edit(shell.wrap(["invalid module name"], cmd="um", trailing=True), parse_mode="html")
            return
        if not _os.path.exists(path):
            if _os.path.exists(_os.path.join("modules", name + ".py")):
                await event.edit(shell.wrap([name + " is system module"], cmd="um", trailing=True), parse_mode="html")
                return
            await event.edit(shell.wrap([name + " not found"], cmd="um", trailing=True), parse_mode="html")
            return
        loader = getattr(self.client, "loader", None)
        if loader is not None:
            try:
                await loader.unload_module(name)
            except Exception:
                pass
        try:
            _os.remove(path)
        except Exception as e:
            await event.edit(shell.wrap(["remove failed: " + _esc(e)], cmd="um", trailing=True), parse_mode="html")
            return
        await event.edit(shell.wrap(["removed " + name], cmd="um", trailing=True), parse_mode="html")

    @command("restart", only_for="owner")
    async def cmd_restart(self, event):
        from core.tetko import db_set
        db_set("updates", "pending_reload", {
            "chat_id": event.chat_id,
            "message_id": event.message.id,
        })
        await event.edit(shell.wrap(["systemctl restart tetko"], cmd="restart", running=True, trailing=False), parse_mode="html")
        await asyncio.sleep(2)
        os.execv(sys.executable, [sys.executable] + sys.argv)
