import asyncio
import aiohttp
from aiogram import Bot
from aiogram.enums import ParseMode

# ====================== НАСТРОЙКИ ======================
BOT_TOKEN = "9026843102:AAGmC4K9R1CsJm5KK80GVbEIcMzHHPpluNM"
CHAT_ID = 547015707
CHECK_INTERVAL = 40  # секунд между проверками
# =======================================================

bot = Bot(token=BOT_TOKEN)
notified_games = set()  # чтобы не спамить один и тот же матч


async def get_live_games():
    url = "https://api-web.nhle.com/v1/score/now"
    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(url, timeout=15) as resp:
                if resp.status != 200:
                    return []
                data = await resp.json()
                return data.get("games", [])
        except Exception as e:
            print(f"Ошибка запроса: {e}")
            return []


def is_target_game(game):
    """Проверяет, подходит ли матч под условие:
    3-й период + ≤ 5 минут + разница 1 шайба
    """
    if game.get("gameState") != "LIVE":
        return False

    period = game.get("periodDescriptor", {}).get("number")
    if period != 3:
        return False

    clock = game.get("clock", {})
    seconds_left = clock.get("secondsRemaining")
    if seconds_left is None or seconds_left > 300:  # больше 5 минут
        return False

    away_score = game.get("awayTeam", {}).get("score")
    home_score = game.get("homeTeam", {}).get("score")
    if away_score is None or home_score is None:
        return False

    if abs(away_score - home_score) != 1:
        return False

    return True


def format_message(game):
    away = game["awayTeam"]
    home = game["homeTeam"]
    away_name = away.get("name", {}).get("default", away.get("abbrev", "Away"))
    home_name = home.get("name", {}).get("default", home.get("abbrev", "Home"))
    away_score = away.get("score", 0)
    home_score = home.get("score", 0)

    seconds = game.get("clock", {}).get("secondsRemaining", 0)
    minutes = seconds // 60
    secs = seconds % 60
    time_str = f"{minutes}:{secs:02d}"

    return (
        f"🚨 <b>Последние 5 минут 3-го периода!</b>\n\n"
        f"<b>{away_name}</b>  {away_score} : {home_score}  <b>{home_name}</b>\n"
        f"⏱ Осталось: <b>{time_str}</b>\n"
        f"Разница: 1 шайба"
    )


async def check_games():
    while True:
        games = await get_live_games()
        for game in games:
            game_id = game.get("id")
            if not game_id or game_id in notified_games:
                continue

            if is_target_game(game):
                text = format_message(game)
                try:
                    await bot.send_message(
                        chat_id=CHAT_ID,
                        text=text,
                        parse_mode=ParseMode.HTML
                    )
                    notified_games.add(game_id)
                    print(f"Отправлено уведомление по матчу {game_id}")
                except Exception as e:
                    print(f"Ошибка отправки: {e}")

        # Чистим старые матчи из памяти (чтобы не раздувать set)
        if len(notified_games) > 50:
            notified_games.clear()

        await asyncio.sleep(CHECK_INTERVAL)


async def main():
    print("Бот запущен. Слежу за NHL...")
    await check_games()


if __name__ == "__main__":
    asyncio.run(main())
