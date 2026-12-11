"""Keeps the rule documents in step with the data.

  python -m game.docs          rewrite the generated sections
  python -m game.docs --check  only report whether they are out of date (exit code 1 if so)

The three documents are written by hand, except the parts between
  <!-- AUTO:name -->  and  <!-- /AUTO:name -->
which come from data/ (roles, boards, rule settings, the night order). Change the JSON, run this, and the
documents follow. A rule setting without a description in SETTING_TEXT below is reported, so a new
setting cannot go undocumented without anyone noticing.
"""
from __future__ import annotations

import collections
import re
import sys
from pathlib import Path

from . import mech as M
from . import night as N

ROOT = Path(__file__).resolve().parent.parent
BASIC = ROOT / "data/rules/basicRule.md"
ROLES = ROOT / "data/roles/roleType.md"
BOARDS = ROOT / "data/presets/plateType.md"

FACTION_ORDER = ["VILLAGER", "WEREWOLF", "THIRD_PARTY"]
SKILL_WORDS = {
    "wolf_suicide": "自爆（直接進入黑夜）", "white_wolf_explode_kill": "自爆並帶走一人",
    "blood_moon_explode_seal": "自爆並封印神職", "day_duel_action": "翻牌決鬥",
}
# What each rule setting means. Values are shown as they are in rule_set.json.
SETTING_TEXT = {
    "witch_first_night_self_heal": "女巫首夜可以自救",
    "witch_later_nights_self_heal": "女巫第二夜起可以自救",
    "guard_can_self_protect": "守衛可以守自己",
    "guard_same_target_restriction": "守衛不能連續兩晚守同一人",
    "guard_and_witch_heal_conflict": "同守同救：同一人同時被守衛守護又被解藥救，仍然死亡",
    "nightmare_can_fear_wolves_after_first_night": "夢魘第二夜起可以恐懼狼隊友",
    "nightmare_first_night_can_fear_wolves": "夢魘首夜可以恐懼狼隊友",
    "nightmare_fear_notice": "私下通知被恐懼的玩家（預設不通知，只是不叫他起來）",
    "sheriff_vote_weight": "警長放逐投票的票數",
    "sheriff_swallow_booms": "幾隻狼在競選時自爆會吞警徽（0 = 依人數：10 人以下單爆、11 人以上雙爆）",
    "crow_extra_votes": "烏鴉詛咒在隔天第一輪放逐投票加的票數",
    "crow_curse_public": "公開被詛咒的玩家",
    "jester_win_ends_game": "小丑被放逐時直接結束遊戲（預設只算小丑個人勝利，遊戲繼續）",
    "tie_draw_days": "連續幾天平票無人出局、且已沒有任何夜晚擊殺能力時判平局（0 = 不啟用）",
    "wolf_beauty_charm_causes": "狼美人哪些死法會帶走被魅惑的人",
    "wolf_beauty_last_wolf_charm": "狼美人是最後一隻狼時，魅惑仍然生效",
    "wolf_beauty_charm_immunity": "被魅惑的人免疫哪些死因（狼美攝夢板用）",
    "wolf_beauty_charm_win_priority": "魅惑帶人完成屠邊時，算狼人勝（優先於平局）",
    "white_wolf_king_explode_win_priority": "白狼王自爆帶人完成屠邊時，算狼人勝（優先於平局）",
    "mech_guard_shield_causes": "機械狼學到守衛時，守護擋得住哪些死因",
    "mech_awaken_kill_invincible": "機械狼（2026）學狼得到的那一刀是無敵刀",
    "mech_invincible_bypass_guard": "無敵刀：守衛擋不住",
    "mech_invincible_bypass_antidote": "無敵刀：女巫看不到刀口，解藥也救不了",
    "mech_invincible_bypass_dreamer": "無敵刀：夢遊者也擋不住",
}
# Night turns that come from game/mech.py (not from a role's JSON abilities), with their priority.
MECH_TURNS = [
    (3, "機械狼 / 大機械狼 / 小機械狼", "學習身分（2026 任一夜一次；2024 首夜，學到另一隻機械狼則第二夜重學）"),
    (3.9, "大、小機械狼", "第二夜：得知對方學到的身分"),
    (9.5, "機械狼", "額外刀：2026 學狼的無敵刀；2024 取得刀權第一晚的第二刀"),
    (19.9, "機械狼（學到守衛）", "守護"),
    (41, "機械狼（學到女巫）", "一次毒藥"),
    (50.5, "機械狼（學到預言家）", "查驗陣營"),
    (51.5, "機械狼（學到通靈師）", "查驗身分"),
]
NOT_BUILT = [
    ("9 人", "飯局狼人殺", "種狼、高級村民"), ("10 人", "幾何爆炸（兩姐妹）", "兩姐妹、狼兄、狼弟"),
    ("10 人", "幾何爆炸（混血兒）", "混血兒"), ("12 人", "咒狐烏鴉", "咒狐"), ("12 人", "暗戀者", "暗戀者"),
    ("12 人", "永序之輪", "定序王子、狼妃"), ("12 人", "純白夜影", "純白之女、狼巫"),
    ("12 人", "時波之亂", "白晝學者、寂夜導師"), ("12 人", "百變狼王", "百變狼王"),
    ("12 人", "鬼魅新娘", "鬼魅新娘"), ("12 人", "喚愛使者", "喚愛使者"), ("12 人", "假面舞者", "舞者、假面"),
    ("12 人", "迷霧鴉影", "鍊金魔女、狼鴉之爪"), ("12 人", "白蛇傳", "許仙、法海、白蛇"),
    ("12 人", "種狼", "種狼、狐狸、鏽劍騎士、高級平民"), ("12 人", "大灰狼占卜師", "大灰狼"),
    ("12 人", "光明與黑暗", "光明／黑暗四神"), ("12 人", "大小機械狼（plateType 原版）", "改用 2024 雙機械狼板"),
    ("12 人", "獵日逐光", "流光伯爵、蝕日侍女"), ("12 人", "偵探警犬", "偵探、警犬、怪盜狼王"),
    ("12 人", "舞龍舞獅", "舞龍舞獅、年獸"), ("12 人", "駭客管理員", "駭客、管理員"),
    ("12 人", "動物夢境", "子狐、河豚、白貓"), ("12 人", "無目之夜", "狼鴉之爪"),
    ("12 人", "邱比特情緣", "狼妃、狼巫、暗戀者"), ("12 人", "恐怖病棟", "好醫生、麻醉師、狼醫生、狼護士"),
    ("12 人", "聖誕老人炸彈客", "聖誕老人、炸彈客"),
]


def load():
    from game_data import load_game_data
    return load_game_data()


def cause_words(causes) -> str:
    return "、".join(N.CAUSE_NAMES.get(c, c) for c in causes) or "（無）"


def value_words(key: str, value) -> str:
    if isinstance(value, bool):
        return "是" if value else "否"
    if isinstance(value, list):
        return cause_words(value) if value else "（無）"
    return str(value)


def day_skills(data: dict, role: dict) -> list[str]:
    lib = data["ability_library"]
    ids = [a["id"] for a in role["abilities"] if a["trigger"] == "DAY_SPEECH"]
    ids += [r for r in role["ability_refs"] if r in lib and lib[r]["trigger"] == "DAY_SPEECH"]
    return ids


def night_line(role: dict) -> str | None:
    parts = []
    for a in role["abilities"]:
        if a["trigger"] not in ("NIGHT", "FIRST_NIGHT") or a["id"] not in N.PANEL_ABILITIES:
            continue
        when = "僅首夜" if a["trigger"] == "FIRST_NIGHT" else (
            f"第 {N.MIN_NIGHT[a['id']]} 夜起每晚" if a["id"] in N.MIN_NIGHT else "每晚")
        parts.append(f"{when}（順位 {a['execution']['priority']:g}）")
    if "wolf_pack_attack" in role["ability_refs"]:
        parts.insert(0, f"與狼隊一起刀人（順位 {N.WOLF_PRIORITY:g}）")
    return "；".join(parts) or None


# ---------------------------------------------------------------- the generated sections
def roles_section(data: dict) -> str:
    cats = data["enums"]["categories"]
    used = collections.defaultdict(list)
    for pid, p in data["presets"].items():
        for rid in dict.fromkeys(p["roles"]):
            used[rid].append(p["name"])
    out = []
    for faction in FACTION_ORDER:
        roles = [(rid, r) for rid, r in data["roles"].items() if r["initial_state"]["faction"] == faction]
        if not roles:
            continue
        out.append(f"## {data['enums']['factions'][faction]}（{len(roles)} 個）\n")
        roles.sort(key=lambda x: (list(cats).index(x[1]["initial_state"]["category"]), x[1]["name"]))
        for rid, r in roles:
            init = r["initial_state"]
            out.append(f"### {r['name']} `{rid}`\n")
            facts = [f"類型：{cats.get(init['category'], init['category'])}"]
            seer = {"VILLAGER": "好人", "WEREWOLF": "狼人", "DYNAMIC": "依學習對象而定"}.get(init["seer_result"])
            facts.append(f"預言家查驗：{seer}")
            if faction == "WEREWOLF":
                skills = [SKILL_WORDS.get(s, s) for s in day_skills(data, r) if s != "day_duel_action"]
                facts.append("自爆：" + ("、".join(skills) if skills else "不可"))
                facts.append("可被狼隊刀：" + ("否" if "no_knife" in r["tags"] else "可（自刀）"))
            elif "day_duel_action" in day_skills(data, r):
                facts.append("白天技能：翻牌決鬥")
            night = night_line(r)
            if r.get("custom_data", {}).get("mech"):
                night = "見下方技能判定（學習與額外刀由 game/mech.py 處理）"
            if night:
                facts.append("夜晚：" + night)
            trig = r.get("death_trigger")
            if trig and trig["effect"]["type"] == "KILL_TARGET":
                facts.append(f"死亡開槍：{cause_words(trig['allowed_causes'])}時可以；"
                             f"{cause_words(trig['forbidden_causes'])}時不行")
            if r.get("preset_only"):
                facts.append("只出現在自己的板子（不在自訂清單）")
            boards = used[rid]
            if not boards:
                facts.append("使用板子：無（只能自訂）")
            elif len(boards) > 6:  # the common roles are on almost every board: a list would only be noise
                facts.append(f"使用板子：{len(boards)} 個板子")
            else:
                facts.append("使用板子：" + "、".join(boards))
            out.append("\n".join(f"- {f}" for f in facts) + "\n")
            out.append(f"**技能介紹**：{r.get('skill_description') or '沒有技能'}\n")
            if r.get("skill_rules"):
                out.append("**判定**\n" + "\n".join(f"- {x}" for x in r["skill_rules"]) + "\n")
    return "\n".join(out).rstrip() + "\n"


def boards_section(data: dict) -> str:
    defaults = data["rule_set"]["settings"]
    roles = data["roles"]
    by_count = collections.defaultdict(list)
    for pid, p in data["presets"].items():
        by_count[p["players"]].append((pid, p))
    out = []
    for n in sorted(by_count):
        out.append(f"## {n} 人局\n")
        for pid, p in by_count[n]:
            out.append(f"### {p['name']} `{pid}`\n")
            cards = collections.defaultdict(list)
            for rid in p["roles"]:
                cards[roles[rid]["initial_state"]["faction"]].append(rid)
            lines = [f"配置（{len(p['roles'])} 張）"]
            for faction in FACTION_ORDER:
                ids = cards.get(faction)
                if ids:
                    names = "、".join(roles[r]["name"] + (f" ×{ids.count(r)}" if ids.count(r) > 1 else "")
                                     for r in dict.fromkeys(ids))
                    lines.append(f"  - {data['enums']['factions'][faction]} {len(ids)}：{names}")
            changed = [(k, v) for k, v in p.get("rules", {}).items() if defaults.get(k) != v]
            if changed:
                lines.append("板子規則（與預設不同）")
                lines += [f"  - {SETTING_TEXT.get(k, k)}：{value_words(k, v)}" for k, v in changed]
            if p.get("sheriff"):
                lines.append("警長競選：選這個板子時自動開啟")
            if p.get("note"):
                lines.append(f"說明：{p['note']}")
            out.append("\n".join(("- " + l) if not l.startswith("  ") else l for l in lines) + "\n")
    return "\n".join(out).rstrip() + "\n"


def night_order_section(data: dict) -> str:
    rows = collections.defaultdict(list)
    for r in data["roles"].values():
        for a in r["abilities"]:
            if a["trigger"] in ("NIGHT", "FIRST_NIGHT") and a["id"] in N.PANEL_ABILITIES and a["id"] != M.LEARN:
                when = "僅首夜" if a["trigger"] == "FIRST_NIGHT" else (
                    f"第 {N.MIN_NIGHT[a['id']]} 夜起" if a["id"] in N.MIN_NIGHT else "每晚")
                rows[(a["execution"]["priority"], when)].append(r["name"])
    table = [(pr, "、".join(names), when) for (pr, when), names in rows.items()]
    table += [(N.WOLF_PRIORITY, "狼隊（刀權持有者）", "每晚"), (5.5, "情侶", "僅首夜（互相確認）"),
              (22.5, "幸運兒（奇蹟商人給的技能）", "拿到禮物的那晚")]
    table += [(pr, who, what) for pr, who, what in MECH_TURNS]
    table.sort(key=lambda x: x[0])
    lines = ["| 順位 | 角色 | 時機 |", "| --- | --- | --- |"]
    lines += [f"| {pr:g} | {who} | {when} |" for pr, who, when in table]
    return "\n".join(lines) + "\n"


def settings_section(data: dict) -> str:
    lines = ["| 設定 | 意思 | 預設 |", "| --- | --- | --- |"]
    for k, v in data["rule_set"]["settings"].items():
        lines.append(f"| `{k}` | {SETTING_TEXT.get(k, '（尚未說明）')} | {value_words(k, v)} |")
    return "\n".join(lines) + "\n"


def causes_section(data: dict) -> str:
    lines = ["| 死因代碼 | 中文 |", "| --- | --- |"]
    lines += [f"| `{c}` | {N.CAUSE_NAMES.get(c, '（未命名）')} |" for c in data["enums"]["death_causes"]]
    return "\n".join(lines) + "\n"


def not_built_section(_data: dict) -> str:
    lines = ["| 人數 | 原文板型 | 缺少的角色 |", "| --- | --- | --- |"]
    lines += [f"| {n} | {name} | {need} |" for n, name, need in NOT_BUILT]
    return "\n".join(lines) + "\n"


SECTIONS = {
    BASIC: {"night_order": night_order_section, "settings": settings_section, "causes": causes_section},
    ROLES: {"roles": roles_section},
    BOARDS: {"boards": boards_section, "not_built": not_built_section},
}


def render(path: Path, text: str, data: dict) -> str:
    for name, make in SECTIONS[path].items():
        pattern = re.compile(rf"(<!-- AUTO:{name} -->\n).*?(<!-- /AUTO:{name} -->)", re.S)
        if not pattern.search(text):
            raise SystemExit(f"{path.name}: 找不到 <!-- AUTO:{name} --> 區塊")
        text = pattern.sub(lambda m: m.group(1) + make(data) + m.group(2), text)
    return text


def main(argv: list[str]) -> int:
    data = load()
    missing = [k for k in data["rule_set"]["settings"] if k not in SETTING_TEXT]
    stale = []
    for path in SECTIONS:
        old = path.read_text(encoding="utf-8")
        new = render(path, old, data)
        if new != old:
            stale.append(path.relative_to(ROOT))
            if "--check" not in argv:
                path.write_text(new, encoding="utf-8")
    if missing:
        print("⚠ 這些規則設定還沒有說明（請補在 game/docs.py 的 SETTING_TEXT）：" + "、".join(missing))
    if "--check" in argv:
        print("文件已是最新。" if not stale else "需要更新：" + "、".join(map(str, stale)) + "（執行 python -m game.docs）")
        return 1 if stale or missing else 0
    print("已更新：" + ("、".join(map(str, stale)) if stale else "（沒有變更）"))
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
