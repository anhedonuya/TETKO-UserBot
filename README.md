# TETKO UserBot

Версия **0.0.10.0**. Юзербот для Telegram на базе Telethon.

**Ядро:** TETKO · **Стиль модулей:** tetko-compat 0.0.9.1

## Автор

- [@anhedonuya](https://github.com/anhedonuya)

## Требования

- **Python 3.10+**
- **pip**, **git**
- **Termux** (Android) / **Linux** (Debian, Ubuntu или другие) / **VPS**

## Установка

### 1. Termux (Android)

    pkg update && pkg upgrade -y
    pkg install python git rust binutils -y
    git clone https://github.com/anhedonuya/TETKO-UserBot.git
    cd TETKO-UserBot
    pip install -r requirements.txt

### 2. Debian / Ubuntu

    sudo apt update
    sudo apt install python3 python3-pip git -y
    git clone https://github.com/anhedonuya/TETKO-UserBot.git
    cd TETKO-UserBot
    pip install -r requirements.txt

### 3. Arch Linux
    sudo pacman -Syu
    sudo pacman -S python3 git
    git clone https://github.com/anhedonuya/TETKO-UserBot.git
    cd TETKO-UserBot
    pip install -r requirements.txt

### 4. Настройка config.json

    cp config.example.json config.json
    nano config.json

Заполни:

- **api_id** — https://my.telegram.org (API Development)
- **api_hash** — там же
- **phone** — номер аккаунта (в формате +7...)
- **inline_bot_token** — токен от @BotFather
- **inline_bot_username** — username бота без @

### 5. Инлайн-бот

Для инлайн-меню нужен свой бот:

1. **@BotFather** → `/newbot`
2. Получить токен (`123456:ABC-DEF...`)
3. `/setinline` → выбрать бота → placeholder
4. Вставить токен и username в `config.json`

## Запуск

    python main.py

**Первый запуск:**
- Telethon запросит код (SMS / Telegram)
- Бот определит `admin_id` и запишет в `config.json`

После старта — баннер и консоль:

    [console] Команды: restart | stop | help

## Команды

- `.ping` — проверить работу
- `.tek` — модули и команды (инлайн-меню)

## Обновление

    cd TETKO-UserBot
    git pull
    pip install -r requirements.txt

Затем `Ctrl+C` → `python main.py`.

## Документация

- [Установка (RU)](docs/ru/installation.md) · [Installation (EN)](docs/en/installation.md)
- [Написание модулей (RU)](docs/ru/modules.md) · [Writing modules (EN)](docs/en/modules.md)
- [Ядро (RU)](docs/ru/kernel.md) · [Kernel (EN)](docs/en/kernel.md)

## Лицензия

MIT. См. [LICENSE](LICENSE).
