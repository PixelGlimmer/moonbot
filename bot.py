# -*- coding: utf-8 -*-
import discord
from discord import app_commands
from discord.ext import commands
import asyncio
import logging
import os
import time
import json
import subprocess
import sys
from datetime import datetime

# ==========================================
# КОНФИГУРАЦИЯ (config.json)
# ==========================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")

if not os.path.exists(CONFIG_PATH):
    print("⚠️ config.json не найден. Запускаю первичную настройку...")
    subprocess.check_call([sys.executable, os.path.join(BASE_DIR, "first_setup.py")])

with open(CONFIG_PATH, "r", encoding="utf-8") as f:
    CONFIG = json.load(f)

TOKEN = CONFIG["token"]
ALLOWED_ROLES = CONFIG.get("allowed_roles", [])
EMOJI_MAP = CONFIG.get("emoji_map", {})
PROXY = CONFIG.get("proxy", "").strip()

if PROXY:
    os.environ["HTTP_PROXY"] = PROXY
    os.environ["HTTPS_PROXY"] = PROXY

# ==========================================
# ЭМОДЗИ
# ==========================================
EMOJI_LOADING = EMOJI_MAP.get(":loading_infobot:", "")
EMOJI_SUCCESS = EMOJI_MAP.get(":galochka_infobot:", "")
EMOJI_DENIED  = EMOJI_MAP.get(":denied_infobot:", "")
EMOJI_DEV     = EMOJI_MAP.get(":dev_infobot:", "")
EMOJI_TIME    = EMOJI_MAP.get(":time_infobot:", "")

# ==========================================
# СТАТИСТИКА
# ==========================================
STATS_FILE = os.path.join(BASE_DIR, "stats.json")

def load_stats():
    default_stats = {
        "messages_sent": 0,
        "members_failed": 0,
        "commands_used": 0,
        "total_broadcasts": 0
    }
    if os.path.exists(STATS_FILE):
        try:
            with open(STATS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default_stats
    return default_stats

def save_stats(stats_data):
    try:
        with open(STATS_FILE, "w", encoding="utf-8") as f:
            json.dump(stats_data, f, ensure_ascii=False, indent=4)
    except Exception as e:
        logger.error(f"Не удалось сохранить статистику: {e}")

STATS = load_stats()

# ==========================================
# ЛОГИРОВАНИЕ
# ==========================================
LOGS_DIR = os.path.join(BASE_DIR, "logs")
if not os.path.exists(LOGS_DIR):
    os.makedirs(LOGS_DIR)

logger = logging.getLogger("discord_bot")
logger.setLevel(logging.INFO)
formatter = logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S")

console_handler = logging.StreamHandler()
console_handler.setFormatter(formatter)
logger.addHandler(console_handler)

file_handler = None

# ==========================================
# БОТ
# ==========================================
intents = discord.Intents.default()
intents.members = True
intents.message_content = True

class MyBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        await self.tree.sync()

bot = MyBot()

def format_message(text: str) -> str:
    if not text:
        return text
    for shortcode, custom_emoji in EMOJI_MAP.items():
        text = text.replace(shortcode, custom_emoji)
    return text

def build_pretty_message(content: str, author_name: str) -> str:
    formatted_content = format_message(content)
    return f"{formatted_content}\n\n-# Отправлено: {author_name}"

def generate_report_embed(total_members: int, success_count: int, failed_closed_dm: list, failed_other: int, elapsed_time: float, author: discord.Member) -> discord.Embed:
    minutes = int(elapsed_time // 60)
    seconds = int(elapsed_time % 60)
    time_str = f"{minutes} мин. {seconds} сек." if minutes > 0 else f"{seconds} сек."
    LOVE = EMOJI_MAP.get(":love_infobot:", "")

    embed = discord.Embed(
        description=f"## {EMOJI_DEV} Анализ рассылки\n**Инициатор:** {author.mention}",
        color=discord.Color.green() if len(failed_closed_dm) == 0 and failed_other == 0 else discord.Color.orange()
    )

    embed.add_field(name=f"{LOVE} Всего", value=f"`{total_members}`", inline=True)
    embed.add_field(name=f"{EMOJI_SUCCESS} Доставлено", value=f"`{success_count}`", inline=True)
    embed.add_field(name=f"{EMOJI_DENIED} Ошибки", value=f"`{len(failed_closed_dm) + failed_other}`", inline=True)
    embed.add_field(name=f"{EMOJI_TIME} Время", value=f"`{time_str}`", inline=False)

    if failed_closed_dm or failed_other > 0:
        details = ""
        if failed_closed_dm:
            details += f"**Закрыты ЛС ({len(failed_closed_dm)}):**\n"
            for member in failed_closed_dm:
                details += f"• {member.mention} (`{member.name}`)\n"
            details += "\n"
        if failed_other > 0:
            details += f"**Другие ошибки:** `{failed_other}`\n"
        embed.add_field(name="📋 Детали ошибок", value=details[:1024], inline=False)
    else:
        embed.add_field(name="✨ Результат", value="Все сообщения доставлены успешно!", inline=False)

    embed.set_footer(text="Kage Information Bot")
    return embed

async def check_whitelist(interaction: discord.Interaction) -> bool:
    if not interaction.guild:
        return False
    author_roles = [role.name for role in interaction.user.roles]
    for allowed_role in ALLOWED_ROLES:
        if allowed_role in author_roles:
            return True

    logger.warning(f"[ОТКАЗ] {interaction.user.name} ({interaction.user.id}) без прав.")
    await interaction.response.send_message("❌ У вас нет роли для использования бота.", ephemeral=True)
    return False

@bot.event
async def on_ready():
    global file_handler
    bot_id = bot.user.id
    current_date = datetime.now().strftime("%Y-%m-%d")
    log_filename = os.path.join(LOGS_DIR, f"bot_{bot_id}_{current_date}.log")

    if file_handler is None:
        file_handler = logging.FileHandler(log_filename, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    logger.info(f"=== БОТ ЗАПУЩЕН: {bot.user} ===")

# ==========================================
# СТАТИСТИКА
# ==========================================
@bot.tree.command(name="статистика", description="Показать подробную статистику бота за всё время")
async def stats(interaction: discord.Interaction):
    if not await check_whitelist(interaction):
        return

    total_attempts = STATS["messages_sent"] + STATS["members_failed"]
    success_rate = (STATS["messages_sent"] / total_attempts * 100) if total_attempts > 0 else 0

    butterfly = EMOJI_MAP.get(":butterfly_infobot:", "")
    dev = EMOJI_MAP.get(":dev_infobot:", "")
    kitty = EMOJI_MAP.get(":cuteKitten_infobot:", "")
    love = EMOJI_MAP.get(":love_infobot:", "")

    embed = discord.Embed(
        title=f"{butterfly} Общая статистика Kage Information",
        description="Статистика собирается за всё время работы бота.",
        color=discord.Color.blurple()
    )

    embed.add_field(name=f"{dev} Запущено рассылок", value=f"`{STATS['total_broadcasts']}`", inline=True)
    embed.add_field(name=f"{butterfly} Вызвано команд", value=f"`{STATS['commands_used']}`", inline=True)
    embed.add_field(name=f"{kitty} Всего попыток", value=f"`{total_attempts}`", inline=True)
    embed.add_field(name=f"{EMOJI_SUCCESS} Доставлено", value=f"`{STATS['messages_sent']}`", inline=True)
    embed.add_field(name=f"{EMOJI_DENIED} Не доставлено", value=f"`{STATS['members_failed']}`", inline=True)
    embed.add_field(name=f"{love} Успешность", value=f"`{success_rate:.1f}%`", inline=True)

    embed.set_footer(text="Статистика обновляется в реальном времени и сохраняется в stats.json")
    await interaction.response.send_message(embed=embed, ephemeral=True)

# ==========================================
# РАССЫЛКА ПО РОЛИ
# ==========================================
@bot.tree.command(name="сообщение_роли", description="Отправить текст роли")
@app_commands.describe(role="Выберите роль", message="Текст")
async def text_role(interaction: discord.Interaction, role: discord.Role, message: str):
    if not await check_whitelist(interaction):
        return
    STATS["commands_used"] += 1
    STATS["total_broadcasts"] += 1
    save_stats(STATS)
    await interaction.response.defer()

    final_text = build_pretty_message(message, interaction.user.display_name)
    members = [m for m in role.members if not m.bot]

    status_msg = await interaction.followup.send(f"{EMOJI_LOADING} Начинаю рассылку для **{len(members)}** участников...")
    start_time = time.time()

    success_count = 0
    failed_closed_dm = []
    failed_other = 0

    for member in members:
        try:
            await member.send(final_text)
            success_count += 1
            STATS["messages_sent"] += 1
        except discord.Forbidden:
            failed_closed_dm.append(member)
            STATS["members_failed"] += 1
        except Exception as e:
            failed_other += 1
            STATS["members_failed"] += 1
            logger.error(f"Ошибка {member.name}: {e}")

        if (success_count + len(failed_closed_dm) + failed_other) % 5 == 0:
            save_stats(STATS)
        await asyncio.sleep(1.5)

    save_stats(STATS)
    elapsed_time = time.time() - start_time
    report_embed = generate_report_embed(len(members), success_count, failed_closed_dm, failed_other, elapsed_time, interaction.user)
    await status_msg.edit(content=None, embed=report_embed)

@bot.tree.command(name="пересылка_роль", description="Переслать сообщение по ссылке роли")
@app_commands.describe(role="Выберите роль", link="Ссылка на сообщение")
async def forward_role(interaction: discord.Interaction, role: discord.Role, link: str):
    if not await check_whitelist(interaction):
        return
    STATS["commands_used"] += 1
    STATS["total_broadcasts"] += 1
    save_stats(STATS)
    await interaction.response.defer()

    try:
        ctx = await bot.get_context(interaction)
        msg = await commands.MessageConverter().convert(ctx, link)
    except commands.BadArgument:
        return await interaction.followup.send("❌ Сообщение не найдено.")

    final_text = build_pretty_message(msg.content, interaction.user.display_name)
    members = [m for m in role.members if not m.bot]

    status_msg = await interaction.followup.send(f"{EMOJI_LOADING} Начинаю пересылку для **{len(members)}** участников...")
    start_time = time.time()

    success_count = 0
    failed_closed_dm = []
    failed_other = 0

    for member in members:
        try:
            await member.send(final_text)
            for att in msg.attachments:
                await member.send(att.url)
            success_count += 1
            STATS["messages_sent"] += 1
        except discord.Forbidden:
            failed_closed_dm.append(member)
            STATS["members_failed"] += 1
        except Exception as e:
            failed_other += 1
            STATS["members_failed"] += 1
            logger.error(f"Ошибка {member.name}: {e}")

        if (success_count + len(failed_closed_dm) + failed_other) % 5 == 0:
            save_stats(STATS)
        await asyncio.sleep(1.5)

    save_stats(STATS)
    elapsed_time = time.time() - start_time
    report_embed = generate_report_embed(len(members), success_count, failed_closed_dm, failed_other, elapsed_time, interaction.user)
    await status_msg.edit(content=None, embed=report_embed)

# ==========================================
# ОДИНОЧНЫЕ ОТПРАВКИ
# ==========================================
@bot.tree.command(name="сообщение_юзер", description="Отправить текст юзеру")
@app_commands.describe(user="Выберите пользователя", message="Текст")
async def text_user(interaction: discord.Interaction, user: discord.Member, message: str):
    if not await check_whitelist(interaction):
        return
    if user.bot:
        return await interaction.response.send_message("❌ Это бот.", ephemeral=True)

    STATS["commands_used"] += 1
    await interaction.response.defer(ephemeral=True)

    final_text = build_pretty_message(message, interaction.user.display_name)
    status_msg = await interaction.followup.send(f"{EMOJI_LOADING} Отправляю сообщение...", ephemeral=True)

    try:
        await user.send(final_text)
        await status_msg.edit(content=f"{EMOJI_SUCCESS} Сообщение успешно отправлено {user.mention}.")
        STATS["messages_sent"] += 1
    except discord.Forbidden:
        await status_msg.edit(content=f"{EMOJI_DENIED} Не удалось отправить: у {user.mention} закрыты ЛС.")
        STATS["members_failed"] += 1

    save_stats(STATS)

@bot.tree.command(name="пересылка_юзер", description="Переслать сообщение по ссылке юзеру")
@app_commands.describe(user="Выберите пользователя", link="Ссылка на сообщение")
async def forward_user(interaction: discord.Interaction, user: discord.Member, link: str):
    if not await check_whitelist(interaction):
        return
    if user.bot:
        return await interaction.response.send_message("❌ Это бот.", ephemeral=True)

    STATS["commands_used"] += 1
    await interaction.response.defer(ephemeral=True)

    try:
        ctx = await bot.get_context(interaction)
        msg = await commands.MessageConverter().convert(ctx, link)
    except commands.BadArgument:
        return await interaction.followup.send("❌ Сообщение не найдено.", ephemeral=True)

    final_text = build_pretty_message(msg.content, interaction.user.display_name)
    status_msg = await interaction.followup.send(f"{EMOJI_LOADING} Пересылаю сообщение...", ephemeral=True)

    try:
        await user.send(final_text)
        for att in msg.attachments:
            await user.send(att.url)
        await status_msg.edit(content=f"{EMOJI_SUCCESS} Сообщение успешно переслано {user.mention}.")
        STATS["messages_sent"] += 1
    except discord.Forbidden:
        await status_msg.edit(content=f"{EMOJI_DENIED} Не удалось отправить: у {user.mention} закрыты ЛС.")
        STATS["members_failed"] += 1

    save_stats(STATS)

if __name__ == "__main__":
    bot.run(TOKEN)
