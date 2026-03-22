import aiohttp
import logging
import json
from config import config

logger = logging.getLogger(__name__)


PLATFORM_TIPS = {
    "instagram": "Instagram: приоритет — Reels (60%), карусели (25%), статичные посты (15%). Используй хэштеги в конце.",
    "telegram": "Telegram: длинные экспертные тексты, посты с форматированием, опросы, файлы. Хэштеги необязательны.",
    "vk": "ВКонтакте: статьи, видео, клипы, опросы. Активная аудитория 25-45 лет.",
    "tiktok": "TikTok: только короткое видео 15-60 сек. Хуки в первые 3 секунды — критично.",
    "youtube": "YouTube Shorts + длинные видео. SEO в заголовках обязателен.",
}

TONE_DESCRIPTIONS = {
    "expert": "экспертный и авторитетный — говоришь как признанный специалист, без лишних слов",
    "friendly": "дружелюбный и тёплый — как советует близкий друг, разговорный стиль",
    "bold": "дерзкий и провокационный — бросаешь вызов, используешь сильные утверждения",
    "funny": "развлекательный и юморной — шутки, мемы, лёгкость",
    "story": "через истории и личный опыт — каждый пост начинается с реального кейса",
}


async def generate_content_plan(
    niche: str,
    platform: str,
    tone: str,
    is_free: bool = False,
    extra_wishes: str = ""
) -> str:
    count = 30 if not is_free else 3
    platform_tip = PLATFORM_TIPS.get(platform, "")
    tone_desc = TONE_DESCRIPTIONS.get(tone, tone)

    prompt = f"""Ты — топовый SMM-стратег с 10 годами опыта. Создай {'демо из 3 постов' if is_free else 'полный контент-план на 30 дней'} для ниши "{niche}" в {platform.upper()}.

Тон: {tone_desc}
{platform_tip}
{"Дополнительные пожелания: " + extra_wishes if extra_wishes else ""}

Верни СТРОГО в следующем формате (без лишнего текста до и после):

{'📋 ДЕМО-ПЛАН (3 поста из 30)' if is_free else '📋 КОНТЕНТ-ПЛАН НА 30 ДНЕЙ'}
Ниша: {niche} | Платформа: {platform.upper()} | Тон: {tone}

{''.join([f'''
День {{i}} | [ФОРМАТ] [ТЕМА]
🎯 Хук: [цепляющая первая строка, макс 10 слов]
📝 Идея: [о чём пост, 1-2 предложения]
#хэштег1 #хэштег2 #хэштег3
''' for i in range(1, count+1)])}

---
💡 СТРАТЕГИЧЕСКАЯ ЗАМЕТКА:
[2-3 предложения о том, почему этот план сработает для данной ниши]

Форматы для использования (выбирай подходящий):
- Для Instagram: 🎬 Reels / 🖼 Карусель / 📸 Пост / 📱 Сторис
- Для Telegram: 📝 Статья / 📊 Опрос / 🎥 Видео / 📌 Пост  
- Для VK: 📝 Статья / 🎬 Клип / 📊 Опрос / 🖼 Галерея
- Для TikTok: 🎬 Видео / 🎵 Тренд / 💬 Дуэт
- Для YouTube: 🎬 Shorts / 📹 Видео

ВАЖНО: Каждый хук должен быть уникальным и цепляющим. Темы должны чередоваться: развлечение, польза, продажи, вовлечение."""

    headers = {
        "Authorization": f"Bearer {config.DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": config.DEEPSEEK_MODEL,
        "messages": [
            {
                "role": "system",
                "content": "Ты профессиональный SMM-стратег. Отвечаешь только на русском языке. Создаёшь чёткие, структурированные контент-планы без лишних слов."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        "temperature": 0.8,
        "max_tokens": 4000 if not is_free else 1500,
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{config.DEEPSEEK_BASE_URL}/chat/completions",
                headers=headers,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=60)
            ) as resp:
                if resp.status != 200:
                    text = await resp.text()
                    logger.error(f"DeepSeek error {resp.status}: {text}")
                    return None
                data = await resp.json()
                return data["choices"][0]["message"]["content"]
    except Exception as e:
        logger.error(f"DeepSeek request failed: {e}")
        return None


async def expand_post(niche: str, platform: str, tone: str, post_topic: str) -> str:
    tone_desc = TONE_DESCRIPTIONS.get(tone, tone)
    prompt = f"""Напиши полный готовый пост для {platform.upper()} в нише "{niche}".
Тема: {post_topic}
Тон: {tone_desc}

Структура:
1. Цепляющий хук (первые 1-2 строки)
2. Основной текст (300-500 слов)  
3. Призыв к действию
4. 5-7 хэштегов

Пиши сразу готовый пост, без пояснений."""

    headers = {
        "Authorization": f"Bearer {config.DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": config.DEEPSEEK_MODEL,
        "messages": [
            {"role": "system", "content": "Ты копирайтер. Пишешь живые, вовлекающие посты для соцсетей на русском языке."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.9,
        "max_tokens": 1000,
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{config.DEEPSEEK_BASE_URL}/chat/completions",
                headers=headers,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
                return data["choices"][0]["message"]["content"]
    except Exception as e:
        logger.error(f"DeepSeek expand_post failed: {e}")
        return None
