# -*- coding: utf-8 -*-
import json
import os
import urllib.request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")


def ask(prompt: str, default: str = "") -> str:
    val = input(f"{prompt}{f' [{default}]' if default else ''}: ").strip()
    return val or default


def test_discord(token: str, proxy: str = "") -> bool:
    url = "https://discord.com/api/v10/users/@me"
    req = urllib.request.Request(url, headers={"Authorization": f"Bot {token}"})
    if proxy:
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy})
        )
    else:
        opener = urllib.request.build_opener()
    try:
        with opener.open(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            print(f"✅ Токен валиден. Бот: {data.get('username')}#{data.get('discriminator', '0')}")
            return True
    except Exception as e:
        print(f"❌ Не удалось проверить токен: {e}")
        return False


def test_proxy(proxy: str) -> bool:
    if not proxy:
        return True
    try:
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy})
        )
        req = urllib.request.Request("https://discord.com/api/v10/gateway")
        with opener.open(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            print(f"✅ Прокси работает. Gateway: {data.get('url')}")
            return True
    except Exception as e:
        print(f"❌ Прокси не отвечает: {e}")
        return False


def main():
    print("=" * 60)
    print(" Kage Information Bot — первичная настройка")
    print("=" * 60)
    print("Мастер создаст config.json и подготовит бота к запуску.\n")

    while True:
        token = ask("Введите токен Discord-бота (из Developer Portal)")
        if token and test_discord(token):
            break
        print("Попробуйте ещё раз.\n")

    proxy = ask("Введите прокси (пусто — без прокси)", "")
    if proxy:
        while not test_proxy(proxy):
            proxy = ask("Прокси не работает. Введите другой или оставьте пустым", "")
            if not proxy:
                break

    roles_raw = ask(
        "Разрешённые роли через запятую",
        "Владелец семьи, Заместитель семьи, Технический администратор"
    )
    roles = [r.strip() for r in roles_raw.split(",") if r.strip()]

    config = {
        "token": token,
        "proxy": proxy,
        "allowed_roles": roles,
        "emoji_map": {
            ":denied_infobot:": "<a:denied_infobot:1570557187707641947>",
            ":love_infobot:": "<a:love_infobot:1570556847390466048>",
            ":cuteKitten_infobot:": "<a:cuteKitten_infobot:1570556845687443546>",
            ":loading_infobot:": "<a:loading_infobot:1570556843829498018>",
            ":galochka_infobot:": "<a:galochka_infobot:1570556826867597312>",
            ":dev_infobot:": "<a:dev_infobot:1570556824476721402>",
            ":time_infobot:": "<a:time_infobot:1570859398144729088>",
            ":butterfly_infobot:": "<a:butterfly_infobot:1570883384475910316>",
            ":fire_infobot:": "<a:fire_infobot:1570883381191774248>",
            ":dance_infobot:": "<a:dance_infobot:1570883378436243506>"
        }
    }

    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
    os.chmod(CONFIG_PATH, 0o600)
    print(f"\n✅ Конфигурация сохранена в {CONFIG_PATH}")
    print("Теперь можно запустить бота: python bot.py")


if __name__ == "__main__":
    main()
