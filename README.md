# 🤖 ContentPlan AI Bot

Telegram-бот для генерации контент-планов на 30 дней с помощью ИИ.

## ✨ Возможности

- 📋 Генерация контент-плана на 30 дней (темы, форматы, хуки, хэштеги)
- 📱 5 платформ: Instagram, Telegram, ВКонтакте, TikTok, YouTube
- 🎭 5 тонов общения
- ✍️ Написание готовых текстов постов (Pro)
- 📁 История планов
- 💳 Оплата через Telegram Stars и CryptoBot (USDT)

## 🆓 Почему это БЕСПЛАТНО для вас

**DeepSeek V3** — китайская модель, открытая для использования:
- Регистрация: https://platform.deepseek.com
- Новый аккаунт получает **$5 бесплатных кредитов**
- Стоимость: ~$0.001 за запрос (1 контент-план ≈ $0.003)
- За $5 можно сгенерировать **~1500 планов** — хватит надолго
- Работает из России без VPN

---

## 🚀 Установка и запуск

### Шаг 1 — Получить токены

**Telegram Bot Token:**
1. Откройте @BotFather в Telegram
2. Напишите `/newbot`
3. Придумайте название и username бота
4. Скопируйте токен

**DeepSeek API Key:**
1. Зайдите на https://platform.deepseek.com
2. Зарегистрируйтесь (можно через Google)
3. API Keys → Create new API key
4. Скопируйте ключ

**CryptoBot Token:**
1. Откройте @CryptoBot в Telegram
2. Напишите `/pay`
3. My Apps → Create App
4. Выберите testnet для тестирования
5. Скопируйте токен

**Ваш Telegram ID:**
- Напишите @userinfobot — он пришлёт ваш ID

---

### Шаг 2 — Настройка

```bash
# Клонируйте или скачайте папку с ботом
cd content_bot

# Создайте файл .env
cp .env.example .env

# Откройте .env и заполните все значения
nano .env   # или любой редактор
```

**Заполните `.env`:**
```env
BOT_TOKEN=1234567890:ABCdefGHI...
DEEPSEEK_API_KEY=sk-...
CRYPTOBOT_TOKEN=12345:ABC...
ADMIN_IDS=ваш_telegram_id
```

---

### Шаг 3 — Запуск

**Локально:**
```bash
# Установите зависимости
pip install -r requirements.txt

# Запустите бота
python bot.py
```

**На сервере (Railway — бесплатно):**
1. Зайдите на https://railway.app
2. New Project → Deploy from GitHub
3. Загрузите папку бота на GitHub
4. В Settings → Variables добавьте все переменные из .env
5. Deploy!

**На сервере (через systemd):**
```bash
# Создайте сервис
sudo nano /etc/systemd/system/contentbot.service

[Unit]
Description=ContentPlan AI Bot
After=network.target

[Service]
Type=simple
WorkingDirectory=/path/to/content_bot
ExecStart=/usr/bin/python3 bot.py
Restart=always
EnvironmentFile=/path/to/content_bot/.env

[Install]
WantedBy=multi-user.target

# Запустите
sudo systemctl enable contentbot
sudo systemctl start contentbot
```

---

## 💰 Монетизация

| Тариф | Цена Stars | Цена USDT | Функции |
|-------|-----------|-----------|---------|
| Free  | —         | —         | 3 идеи (1 раз) |
| Basic | 150 ⭐    | $1.99     | Полный план 30 дней, безлимит |
| Pro   | 300 ⭐    | $3.99     | Всё + написание постов |

**Финансовая модель (100 платящих пользователей):**
- Выручка: ~49 000 ₽/мес
- Расходы DeepSeek: ~300 ₽/мес (100 планов × $0.003)
- **Прибыль: ~48 700 ₽/мес**

---

## 🛠 Команды администратора

```
/admin           — панель статистики
/stats           — быстрая статистика
/give_premium <user_id> <basic|pro> [days]  — выдать подписку
```

---

## 📁 Структура проекта

```
content_bot/
├── bot.py           — точка входа
├── config.py        — конфигурация
├── database.py      — SQLite база данных
├── ai_service.py    — DeepSeek API
├── keyboards.py     — все клавиатуры
├── middlewares.py   — анти-флуд
├── handlers/
│   ├── start.py     — /start, профиль, планы
│   ├── plan.py      — генерация планов (FSM)
│   ├── payment.py   — Stars + CryptoBot
│   └── admin.py     — админ-панель
├── data/
│   └── bot.db       — база данных (создаётся автоматически)
├── requirements.txt
└── .env.example
```

---

## ❓ Частые вопросы

**Нужен ли VPN?**
Нет. DeepSeek работает из России. Railway тоже доступен.

**Как протестировать оплату?**
Используйте CryptoBot testnet — там есть тестовые монеты.

**Как изменить цены?**
В файле `config.py` — переменные `PRICE_BASIC_STARS`, `PRICE_PRO_STARS`, `PRICE_BASIC_USDT`, `PRICE_PRO_USDT`.

**Можно добавить другие языки?**
Все тексты в `handlers/start.py` — просто поменяйте на нужный язык.
