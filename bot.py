# ============================================================
# PRIVATE VOICE ROOMS BOT
# Python 3.12
# disnake
#
# Установка:
# pip install disnake
#
# Команды:
# Нет команд, бот автоматический
# ============================================================

import os
import json
from pathlib import Path
from datetime import datetime
import disnake
from disnake.ext import commands

# ============================================================
# ТОКЕН (из переменных окружения)
# ============================================================

TOKEN = os.getenv("DISCORD_TOKEN", "")

# ============================================================
# НАСТРОЙКИ (ИЗМЕНИТЕ НА СВОИ!)
# ============================================================

CATEGORY_ID = 1542961365172625489  # ID категории, где будут создаваться комнаты
CREATOR_CHANNEL_ID = 1543951716054204457  # ID канала, при входе в который создаётся комната

# ============================================================
# ДАННЫЕ
# ============================================================

DATA_FILE = Path("rooms_data.json")

# ============================================================
# ЗАГРУЗКА/СОХРАНЕНИЕ
# ============================================================

def load_rooms():
    if not DATA_FILE.exists():
        return {}
    
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except:
        return {}

def save_rooms():
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(active_rooms, f, ensure_ascii=False, indent=4, default=str)
    except Exception as e:
        print(f"[ОШИБКА] Сохранение: {e}")

active_rooms = load_rooms()

# ============================================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ============================================================

def create_room_embed(bot, guild: disnake.Guild, room: disnake.VoiceChannel):
    data = active_rooms.get(str(room.id))
    if not data:
        return disnake.Embed(title="Ошибка", description="Комната не найдена.", color=disnake.Color.red())

    owner = guild.get_member(data["owner"])
    created = datetime.fromisoformat(data["created"]).timestamp() if "created" in data else 0
    status = "🔴 Закрыта" if data.get("locked", False) else "🟢 Открыта"
    limit = "∞" if room.user_limit == 0 else str(room.user_limit)
    humans = len([m for m in room.members if not m.bot])

    embed = disnake.Embed(
        title="🎙️ Управление приватной комнатой",
        description="Добро пожаловать в вашу личную комнату.\nИспользуйте кнопки ниже для управления.",
        color=0x5865F2
    )

    embed.add_field(name="👑 Владелец", value=owner.mention if owner else "Не найден", inline=True)
    embed.add_field(name="📊 Статус", value=status, inline=True)
    embed.add_field(name="👥 Участники", value=f"{humans}/{limit}", inline=True)
    embed.add_field(name="🕒 Создана", value=f"<t:{int(created)}:F>\n<t:{int(created)}:R>", inline=False)
    embed.add_field(name="🔒 Закрыть / Открыть", value="Изменяет доступ к комнате.", inline=False)
    embed.add_field(name="🎯 Лимит участников", value="Увеличивает лимит на 1. После 10 сбрасывается.", inline=False)

    embed.set_thumbnail(url=owner.display_avatar.url if owner else guild.icon.url)
    embed.set_footer(text=f"{bot.user.name} • Voice Manager", icon_url=bot.user.display_avatar.url)

    return embed

async def update_room_panel(bot, room: disnake.VoiceChannel):
    room_id = str(room.id)
    if room_id not in active_rooms:
        return

    data = active_rooms[room_id]
    message_id = data.get("message")

    if not message_id:
        return

    try:
        message = await room.fetch_message(message_id)
        await message.edit(
            embed=create_room_embed(bot, room.guild, room),
            view=RoomControlView(bot)
        )
    except Exception as e:
        print(f"[ОШИБКА] Обновление панели: {e}")

# ============================================================
# КНОПКИ УПРАВЛЕНИЯ
# ============================================================

class RoomControlView(disnake.ui.View):
    def __init__(self, bot):
        self.bot = bot
        super().__init__(timeout=None)

    @disnake.ui.button(emoji="🔒", style=disnake.ButtonStyle.secondary, custom_id="room_lock")
    async def lock_button(self, button: disnake.ui.Button, inter: disnake.MessageInteraction):
        if not inter.author.voice:
            return await inter.response.send_message("❌ Вы должны находиться в своей комнате.", ephemeral=True)

        room = inter.author.voice.channel
        room_id = str(room.id)

        if room_id not in active_rooms:
            return await inter.response.send_message("❌ Это не приватная комната.", ephemeral=True)

        data = active_rooms[room_id]

        if data["owner"] != inter.author.id:
            return await inter.response.send_message("❌ Только владелец комнаты может использовать эту кнопку.", ephemeral=True)

        overwrite = room.overwrites_for(inter.guild.default_role)

        if data.get("locked", False):
            overwrite.connect = None
            await room.set_permissions(inter.guild.default_role, overwrite=overwrite)
            data["locked"] = False
            text = "🟢 Комната успешно открыта."
        else:
            overwrite.connect = False
            await room.set_permissions(inter.guild.default_role, overwrite=overwrite)
            data["locked"] = True
            text = "🔴 Комната успешно закрыта."

        save_rooms()
        await update_room_panel(self.bot, room)
        await inter.response.send_message(text, ephemeral=True)

    @disnake.ui.button(emoji="🎯", style=disnake.ButtonStyle.secondary, custom_id="room_limit")
    async def limit_button(self, button: disnake.ui.Button, inter: disnake.MessageInteraction):
        if not inter.author.voice:
            return await inter.response.send_message("❌ Вы должны находиться в своей комнате.", ephemeral=True)

        room = inter.author.voice.channel
        room_id = str(room.id)

        if room_id not in active_rooms:
            return await inter.response.send_message("❌ Это не приватная комната.", ephemeral=True)

        data = active_rooms[room_id]

        if data["owner"] != inter.author.id:
            return await inter.response.send_message("❌ Только владелец комнаты может менять лимит.", ephemeral=True)

        current = room.user_limit

        if current >= 10:
            new_limit = 0
            msg = "♾️ Лимит отключён."
        else:
            new_limit = current + 1
            msg = f"👥 Новый лимит: **{new_limit}**"

        await room.edit(user_limit=new_limit)
        await update_room_panel(self.bot, room)
        await inter.response.send_message(msg, ephemeral=True)

# ============================================================
# БОТ
# ============================================================

intents = disnake.Intents.default()
intents.guilds = True
intents.voice_states = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

# ============================================================
# СОБЫТИЯ
# ============================================================

@bot.event
async def on_ready():
    bot.add_view(RoomControlView(bot))
    print("=" * 50)
    print(f"✅ Бот запущен как {bot.user}")
    print(f"✅ ID: {bot.user.id}")
    print(f"✅ Серверов: {len(bot.guilds)}")
    print("✅ Private Rooms: ONLINE")
    print("=" * 50)

    try:
        await bot.sync_global_commands()
        print("✅ Команды синхронизированы!")
    except Exception as e:
        print(f"⚠️ Ошибка синхронизации: {e}")

@bot.event
async def on_voice_state_update(member: disnake.Member, before: disnake.VoiceState, after: disnake.VoiceState):
    # ======================================
    # КИК ИЗ ЗАКРЫТОЙ КОМНАТЫ
    # ======================================

    if after.channel:
        room_id = str(after.channel.id)
        if room_id in active_rooms:
            data = active_rooms[room_id]
            if data.get("locked", False) and member.id != data["owner"]:
                try:
                    await member.move_to(None, reason="Закрытая приватная комната")
                except disnake.Forbidden:
                    pass
                return

    # ======================================
    # СОЗДАНИЕ КОМНАТЫ
    # ======================================

    if after.channel and after.channel.id == CREATOR_CHANNEL_ID:
        category = bot.get_channel(CATEGORY_ID)

        if not isinstance(category, disnake.CategoryChannel):
            return

        room = await category.create_voice_channel(
            name=f"⚫・{member.display_name}",
            user_limit=0
        )

        room_id = str(room.id)
        active_rooms[room_id] = {
            "owner": member.id,
            "created": datetime.now().isoformat(),
            "locked": False,
            "message": None
        }
        save_rooms()

        await member.move_to(room)

        panel = await room.send(
            embed=create_room_embed(bot, member.guild, room),
            view=RoomControlView(bot)
        )

        active_rooms[room_id]["message"] = panel.id
        save_rooms()

    # ======================================
    # ОБНОВЛЕНИЕ ПАНЕЛИ
    # ======================================

    if before.channel and str(before.channel.id) in active_rooms:
        await update_room_panel(bot, before.channel)

    if after.channel and str(after.channel.id) in active_rooms:
        await update_room_panel(bot, after.channel)

    # ======================================
    # УДАЛЕНИЕ ПУСТОЙ КОМНАТЫ
    # ======================================

    if before.channel:
        room_id = str(before.channel.id)
        if room_id in active_rooms:
            humans = [m for m in before.channel.members if not m.bot]
            if len(humans) == 0:
                active_rooms.pop(room_id, None)
                save_rooms()
                try:
                    await before.channel.delete()
                except disnake.NotFound:
                    pass

# ============================================================
# ЗАПУСК
# ============================================================

if not TOKEN:
    raise RuntimeError("❌ Токен не найден! Установите переменную окружения DISCORD_TOKEN")

bot.run(TOKEN)