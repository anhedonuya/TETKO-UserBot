# TETKO UserBot

TETKO — модульный юзербот, который работает от имени твоего аккаунта Telegram через `telethon-tetko`. Версия ядра: `0.0.10.0`. API для новых модулей: `tetko-compat 0.9.1`.

## Установка

Нужен Python 3.10 или новее. Если репозиторий уже скачан, в его папке начни с `python3 -m venv .venv`.

**Termux (Android):**

    pkg update && pkg upgrade
    pkg install python python-pip python-ensurepip-wheels git clang make pkg-config rust binutils libffi openssl libxml2 libxslt

`pip` в Termux обновляется через `pkg`, а не через `pip install --upgrade pip`. Часть зависимостей может собираться из исходников, если для твоей версии Python и архитектуры нет готовых пакетов.

**Debian / Ubuntu:**

    sudo apt update
    sudo apt install git python3 python3-venv python3-dev build-essential pkg-config cargo libffi-dev libssl-dev libxml2-dev libxslt1-dev

**Клонирование и зависимости:**

    git clone https://github.com/anhedonuya/TETKO-UserBot.git
    cd TETKO-UserBot
    python3 -m venv .venv
    . .venv/bin/activate
    python -m pip install -r requirements.txt

## Первый запуск

    umask 077
    python main.py

Если `config.json` ещё не настроен, мастер спросит `api_id` и `api_hash` (на [my.telegram.org](https://my.telegram.org) → API development tools), номер телефона и нужен ли прокси. Telethon запросит код входа и, если включена двухэтапная проверка, пароль. `admin_id` заполняется автоматически, если не задан. Для ручной настройки есть [config.example.json](config.example.json).

Для инлайн-кнопок создай отдельного бота через `@BotFather` (`/newbot` и `/setinline`), добавь его токен как `inline_bot_token` в `config.json` и перезапусти TETKO. Имя бота основной клиент получит сам. Без токена юзербот запускается без инлайн-бота.

Не публикуй `config.json` и файлы `*.session`. Сторонние модули запускаются с правами процесса юзербота — ставь только те, код которых проверил.

## Команды

Префикс по умолчанию — `.`.

| Команда | Что делает |
| --- | --- |
| `.ping`, `.latency`, `.info` | Диагностика, задержка и сведения о системе |
| `.tek`, `.cfg` | Список модулей и их настройки |
| `.dlm` | Каталог модулей |
| `.proxy`, `.logchat` | Настройки прокси и чата для логов |
| `.trusted` | Управление доверенными пользователями |
| `.setlang ru` | Переключение языка (`ru`, `en`, `uk`) |

Команды локальной консоли: `help`, `restart`, `stop`. Журнал работы: `tetko.log`.

## Для разработчиков

Ядро — `core/tetko/`, встроенные модули — `modules/`, пользовательские — `modules_custom/`. См. [API модулей](docs/ru/modules.md). Для старых MCUB-модулей есть слой совместимости.

Автор: `@anhedonuya`. Лицензия: [MIT](LICENSE).
