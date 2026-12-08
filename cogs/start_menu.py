"""/werewolf start menu (host only, private).
Screen A: pick the number of players. Screen B: page through the boards for that number."""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

import discord

from game.models import FACTION_EMOJI, FACTION_NAMES, release_title, rules_text
from game.setup import default_roles
from game.validate import role_problems

if TYPE_CHECKING:
    from .lobby import Lobby

CUSTOM = "__custom__"
SKILL_LINE_CHARS = 60
WELCOME = "歡迎來到狼人殺！選擇人數開始新的一局  "


def skill_line(role: dict, limit: int = SKILL_LINE_CHARS) -> str:
    """First sentence of a role's skill text, cut to `limit` characters."""
    text = (role.get("skill_description") or "").strip()
    if not text:
        return "沒有技能"
    first = re.split(r"[。！？\n]", text)[0].strip() or text
    return first if len(first) <= limit else first[: limit - 1] + "…"


def boards_by_count(data: dict) -> dict[int, list[dict]]:
    """{players: [board, ...]} from the presets, in file order. A board is a plain dict."""
    groups: dict[int, list[dict]] = {}
    for pid, p in data["presets"].items():
        groups.setdefault(p["players"], []).append({
            "id": pid, "name": p["name"], "roles": p["roles"], "rules": p.get("rules", {}),
            "note": p.get("note"), "players": p["players"],
        })
    return dict(sorted(groups.items()))


def basic_board(count: int) -> dict:
    """Stand-in for a player count with no preset: a balanced set the host can edit later."""
    return {
        "id": CUSTOM, "name": f"{count} 人基本配置", "roles": default_roles(count), "rules": {},
        "note": "沒有這個人數的官方板型，這是依人數產生的基本配置，開局後可在「設定遊戲」自訂。",
        "players": count,
    }


class CountSelect(discord.ui.Select):
    def __init__(self, groups: dict[int, list[dict]], current: int | None):
        counts = range(min(groups), max(groups) + 1)
        options = [
            discord.SelectOption(
                label=f"{n} 人", value=str(n), default=(n == current),
                description=f"{len(groups[n])} 款板型" if n in groups else "無官方板型，用基本配置",
            )
            for n in counts
        ]
        super().__init__(placeholder="人數：請選擇", options=options[:25], row=0 if current is None else 2)

    async def callback(self, interaction: discord.Interaction):
        await self.view.choose_count(interaction, int(self.values[0]))


class SkillSelect(discord.ui.Select):
    """Full skill text of one of these roles, as a private message (only the one who picked sees it)."""

    def __init__(self, data: dict, role_ids: list[str], row: int = 1):
        options = [
            discord.SelectOption(label=data["roles"][rid]["name"][:100], value=rid,
                                 description=skill_line(data["roles"][rid], 100))
            for rid in list(dict.fromkeys(role_ids))[:25]
        ]
        super().__init__(placeholder="🔍 查看完整技能（選一個角色）", options=options, row=row)
        self.data = data

    async def callback(self, interaction: discord.Interaction):
        role = self.data["roles"][self.values[0]]
        text = "📖 **技能介紹**\n" + (role.get("skill_description") or "沒有技能")
        rules = role.get("skill_rules") or []
        if rules:
            text += "\n\n📜 **規則**\n" + "\n".join(f"• {r}" for r in rules)
        await interaction.response.send_message(
            embed=discord.Embed(title=role["name"], description=text[:4000], color=discord.Color.dark_red()),
            ephemeral=True,
        )


class RoleIntroView(discord.ui.View):
    """角色介紹 for anyone: the roles of this game, each one's full skill text on request."""

    def __init__(self, data: dict, role_ids: list[str]):
        super().__init__(timeout=300)
        self.add_item(SkillSelect(data, role_ids, row=0))


def role_intro(data: dict, role_ids: list[str]) -> tuple[str, "RoleIntroView | None"]:
    """The private reply to the 角色介紹 button: the text, and a role picker (None if there are no roles)."""
    ids = list(dict.fromkeys(role_ids))
    if not ids:
        return "目前還沒有設定角色。", None
    names = "、".join(data["roles"][rid]["name"] for rid in ids)
    return f"📖 **角色介紹**（本局角色：{names}）\n選一個角色查看完整技能：", RoleIntroView(data, ids)


class StartWizard(discord.ui.View):
    """/werewolf: pick the number of players (A), then a board for it (B). Host only."""

    def __init__(self, cog: "Lobby", host: discord.abc.User):
        super().__init__(timeout=180)
        self.cog, self.host = cog, host
        self.data = cog.bot.game_data
        self.groups = boards_by_count(self.data)
        self.count: int | None = None
        self.boards: list[dict] = []
        self.index = 0
        self.build()

    # ---- screens
    def build(self) -> None:
        self.clear_items()
        if self.count is None:
            self.add_item(CountSelect(self.groups, None))
            custom = discord.ui.Button(label="自訂配置", emoji="✏️", style=discord.ButtonStyle.secondary, row=1)
            custom.callback = self._open_custom
            self.add_item(custom)
            return
        board = self.boards[self.index]
        if len(self.boards) > 1:
            self._button("◀ 上一個", None, discord.ButtonStyle.secondary, 0, self._step(-1))
            self._button("下一個 ▶", None, discord.ButtonStyle.secondary, 0, self._step(1))
        self._button("用這個板型開局", "🚀", discord.ButtonStyle.success, 0, self._open_board)
        self._button("← 返回", None, discord.ButtonStyle.secondary, 0, self._back)
        self.add_item(SkillSelect(self.data, board["roles"]))
        self.add_item(CountSelect(self.groups, self.count))

    def _button(self, label, emoji, style, row, callback) -> None:
        button = discord.ui.Button(label=label, emoji=emoji, style=style, row=row)
        button.callback = callback
        self.add_item(button)

    def embed(self, note: str = "") -> discord.Embed:
        title = release_title(self.data)
        if self.count is None:
            return discord.Embed(title=title, description=(note + "\n\n" if note else "") + WELCOME,
                                 color=discord.Color.dark_red())
        board = self.boards[self.index]
        roles = self.data["roles"]
        total = len(self.boards)
        lines = [note] if note else []
        header = f"**{self.index + 1} / {total}**"
        if 1 < total <= 15:
            header += "　" + " ".join("●" if i == self.index else "○" for i in range(total))
        lines += [header, "", f"**{board['name']}**", "─────────────────────"]
        by_faction: dict[str, list[str]] = {}
        for rid in board["roles"]:
            by_faction.setdefault(roles[rid]["initial_state"]["faction"], []).append(rid)
        order = [f for f in FACTION_NAMES if f in by_faction] + sorted(set(by_faction) - set(FACTION_NAMES))
        for faction in order:
            ids = by_faction[faction]
            lines.append(f"{FACTION_EMOJI.get(faction, '🎭')} **{FACTION_NAMES.get(faction, faction)}（{len(ids)}）**")
            for rid in dict.fromkeys(ids):
                n = ids.count(rid)
                lines.append(f"• {roles[rid]['name']}{f' ×{n}' if n > 1 else ''}")
        extras = [t for t in (rules_text(board["rules"]), board["note"]) if t]
        if extras:
            lines += ["", "📝 " + "\n📝 ".join(extras)]
        unsupported = [roles[r]["name"] for r in dict.fromkeys(board["roles"]) if role_problems(self.data, r)]
        if unsupported:
            lines.append("⚠️ 技能尚未實作：" + "、".join(unsupported))
        return discord.Embed(title=f"🐺 {self.count} 人板型", description="\n".join(lines)[:4000],
                             color=discord.Color.dark_red())

    async def show(self, interaction: discord.Interaction, note: str = "") -> None:
        self.build()
        await interaction.response.edit_message(embed=self.embed(note), view=self)

    # ---- actions
    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.host.id:
            await interaction.response.send_message("這是開局者的選單。", ephemeral=True)
            return False
        return True

    async def choose_count(self, interaction: discord.Interaction, count: int) -> None:
        self.count, self.index = count, 0
        self.boards = self.groups.get(count) or [basic_board(count)]
        await self.show(interaction)

    def _step(self, delta: int):
        async def callback(interaction: discord.Interaction):
            self.index = (self.index + delta) % len(self.boards)
            await self.show(interaction)
        return callback

    async def _back(self, interaction: discord.Interaction) -> None:
        self.count = None
        await self.show(interaction)

    async def _open_board(self, interaction: discord.Interaction) -> None:
        await self.chose_board(interaction, self.boards[self.index])

    async def _open_custom(self, interaction: discord.Interaction) -> None:
        await self.chose_board(interaction, {"id": CUSTOM, "players": None})

    async def chose_board(self, interaction: discord.Interaction, board: dict) -> None:
        error = await self.cog.open_lobby(interaction, board["id"], board.get("players"))
        if error:
            await self.show(interaction, f"⚠️ {error}")
            return
        self.stop()
        await interaction.response.edit_message(
            content="✅ 已開啟，請到頻道裡的報名訊息操作（⚙️ 設定遊戲 可以再改板型與設定）。", embed=None, view=None)
