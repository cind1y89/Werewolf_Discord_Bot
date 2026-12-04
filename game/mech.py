"""Mechanical wolves: 娛樂百分百 2026 單機械狼 (mechanical_wolf) and 2024 雙機械狼 (big_mechanical_wolf,
small_mechanical_wolf). Learning a player's identity, the skills that brings, the knife phases, the extra
kill, the invincible knife and the one-time shield. Pure logic, no Discord code.

Which kind of mechanical wolf a role is comes from its JSON: custom_data.mech =
  {"variant": "single" | "double", "rank": "big" | "small" (double only), "learn": "ANY_NIGHT" | "FIRST_NIGHT"}
What the board changes (the shield's causes, what the invincible knife breaks) are rule settings:
  mech_guard_shield_causes, mech_invincible_bypass_guard / _antidote / _dreamer.

Player state (custom_state):
  mech_learned        role id learned (the latest one)    mech_learned_night  night it was learned
  mech_learn_count    how many times it learned            mech_must_relearn   learned the other mechanical wolf
  mech_awaken_left    one-time 覺醒刀 (single, learned wolf)  mech_shield_left  one-time shield (learned guard)
  mech_poison_left    one-time poison (learned witch)      mech_last_guarded   no two nights in a row
"""
from __future__ import annotations

import copy
import random

from .models import Game, Player

EXTRA_KILL = "MECH_EXTRA_KILL"  # the cause of a 覺醒刀 / 雙刀 victim (a wolf knife, kept apart from the pack's)
KNIFE_CAUSES = ("WOLF_ATTACK", EXTRA_KILL)

LEARN = "mimic_target_ability"
AWAKEN = "mech_awaken_kill"   # 2026: one-time extra knife after learning a wolf
EXTRA = "mech_extra_kill"     # 2024: the second knife on the first night of a mechanical wolf's knife phase
GUARD = "mech_guard"
POISON = "mech_poison"
CHECK = "mech_check"          # learned psychic: exact identity
SEER = "mech_seer"            # learned seer: faction
INFO = "mech_info"            # 2024 night 2: each learns what the other learned


# ---------------------------------------------------------------- who is what
def spec(game: Game, player: Player) -> dict | None:
    role = game.role_of(player)
    return (role or {}).get("custom_data", {}).get("mech")


def is_mech(game: Game, player: Player) -> bool:
    return spec(game, player) is not None


def rank(game: Game, player: Player) -> str | None:
    s = spec(game, player)
    return s.get("rank") if s else None


def mechs(game: Game) -> list[Player]:
    """All mechanical wolves, big before small."""
    order = {"big": 0, "small": 1, None: 2}
    return sorted((p for p in game.players.values() if is_mech(game, p)), key=lambda p: order[rank(game, p)])


def ranked(game: Game) -> dict[str, Player]:
    return {rank(game, p): p for p in mechs(game) if rank(game, p)}


def other_mech(game: Game, player: Player) -> Player | None:
    return next((p for p in mechs(game) if p.id != player.id), None)


def st(player: Player) -> dict:
    return player.state["custom_state"]


def _settings(game: Game) -> dict:
    return {**game.data["rule_set"]["settings"], **game.rule_overrides}


# ---------------------------------------------------------------- learning
def learned(player: Player) -> str | None:
    return st(player).get("mech_learned")


def active(player: Player, night: int) -> bool:
    """Learned skills work from the night after the learning."""
    return learned(player) is not None and night > st(player).get("mech_learned_night", night)


def learned_role(game: Game, player: Player) -> dict | None:
    rid = learned(player)
    return game.data["roles"].get(rid) if rid else None


def learned_wolf(game: Game, player: Player) -> bool:
    """Learned a wolf (not the other mechanical wolf)."""
    role = learned_role(game, player)
    return bool(role and role["initial_state"]["faction"] == "WEREWOLF" and not role.get("custom_data", {}).get("mech"))


def can_learn(game: Game, player: Player, night: int) -> bool:
    s = spec(game, player)
    if not s or not player.state.get("is_alive"):
        return False
    count = st(player).get("mech_learn_count", 0)
    if s["learn"] == "ANY_NIGHT":
        return count == 0
    # FIRST_NIGHT: once on night 1; a second time on night 2 only after learning the other mechanical wolf
    return (night == 1 and count == 0) or (night == 2 and count == 1 and bool(st(player).get("mech_must_relearn")))


def learn_options(game: Game, player: Player) -> list[Player]:
    options = [p for p in game.players.values() if p.state.get("is_alive") and p.id != player.id]
    if st(player).get("mech_must_relearn"):  # the second learning cannot take the other mechanical wolf again
        options = [p for p in options if not is_mech(game, p)]
    return options


def learn(game: Game, player: Player, target: Player, night: int) -> None:
    """Learn the target's identity. The target is not told. Skills start the next night."""
    role = game.role_of(target)
    c = st(player)
    c["mech_learned"] = target.role_id
    c["mech_learned_night"] = night
    c["mech_learn_count"] = c.get("mech_learn_count", 0) + 1
    c["mech_must_relearn"] = bool(role.get("custom_data", {}).get("mech")) and spec(game, player)["learn"] == "FIRST_NIGHT"
    player.state["seer_result"] = target.state.get("seer_result", "VILLAGER")
    for key in ("mech_awaken_left", "mech_shield_left", "mech_poison_left"):
        c.pop(key, None)
    if target.role_id == "witch":
        c["mech_poison_left"] = 1
    elif target.role_id == "guard":
        c["mech_shield_left"] = 1
    elif learned_wolf(game, player) and spec(game, player)["variant"] == "single":
        c["mech_awaken_left"] = 1
    if role.get("death_trigger") and role["death_trigger"]["effect"]["type"] == "KILL_TARGET":
        for name, res in copy.deepcopy(role.get("resources", {})).items():  # the hunter's bullet
            player.state["resources"].setdefault(name, res)


def shown_role(game: Game, player: Player) -> dict:
    """The identity an exact check (psychic, gargoyle) shows: what a mechanical wolf learned, once it has."""
    if is_mech(game, player) and learned(player):
        return learned_role(game, player)
    return game.role_of(player)


def trigger_role(game: Game, player: Player) -> dict | None:
    """The role whose death trigger applies: a mechanical wolf who learned the hunter shoots like one."""
    if is_mech(game, player):
        role = learned_role(game, player)
        if role and role.get("death_trigger") and role["death_trigger"]["effect"]["type"] == "KILL_TARGET":
            return role
    return game.role_of(player)


# ---------------------------------------------------------------- knife phases
def knife_holders(game: Game, pack: list[Player], solo: list[Player]) -> list[Player]:
    """Who carries the wolves' knife. Without ranked mechanical wolves: the pack, then the solo wolves.
    2024: the regular pack (with a small wolf who joined it), then the big wolf alone, then the small wolf.
    The two mechanical wolves never wake together: a small wolf who joined the pack waits while the big one leads."""
    r = ranked(game)
    regular = [p for p in pack if not is_mech(game, p)]
    if any(p.state["is_alive"] for p in regular) or not r:
        if any(p.state["is_alive"] for p in pack):
            return pack
        return solo if any(p.state["is_alive"] for p in solo) else []
    big, small = r.get("big"), r.get("small")
    if big and big.state["is_alive"]:
        return [big]
    if small and small.state["is_alive"]:
        return [small]
    others = [p for p in solo if not is_mech(game, p) and p.state["is_alive"]]
    return others


def knife_phase(game: Game, holders: list[Player]) -> str:
    """'big' / 'small' while that mechanical wolf leads the knife, else 'pack'. A living regular wolf among
    the holders means the regular pack still leads (a small wolf who joined it does not change that)."""
    living = [p for p in holders if p.state["is_alive"]]
    if any(not is_mech(game, p) for p in living):
        return "pack"
    ids = {p.id for p in living}
    for name in ("big", "small"):
        p = ranked(game).get(name)
        if p and p.id in ids:
            return name
    return "pack"


def note_phase(game: Game, holders: list[Player], night: int) -> None:
    game.knife_phase_first.setdefault(knife_phase(game, holders), night)


def first_phase_night(game: Game, phase: str, night: int) -> bool:
    return game.knife_phase_first.get(phase, night) == night


def both_learned_wolf(game: Game) -> bool:
    r = ranked(game)
    return len(r) == 2 and all(learned_wolf(game, p) for p in r.values())


def join_night(game: Game) -> int | None:
    """2024, both learned a wolf: the small wolf joins the pack the night after the later of the two learnings."""
    if not both_learned_wolf(game):
        return None
    return max(st(p)["mech_learned_night"] for p in ranked(game).values()) + 1


def start_night(game: Game, state) -> None:
    """Before the night's turns: forget last night's shield; the small wolf may join the pack (invincible knife)."""
    game.mech_shield = {}
    for p in mechs(game):  # the relearning chance is night 2 only (dead on night 2, or no one to learn: it is gone)
        if state.number > 2 and st(p).get("mech_must_relearn"):
            st(p)["mech_must_relearn"] = False
    night = join_night(game)
    small = ranked(game).get("small")
    if night == state.number and small and small.state["is_alive"] and not st(small).get("joined_pack"):
        st(small)["joined_pack"] = True
        state.extra["invincible"] = True
        state.log.append(f"小機械狼 {small.seat}號 回歸狼隊，今晚狼隊的刀是無敵刀。")


# ---------------------------------------------------------------- tonight's mechanical-wolf turns
def turns(game: Game, state, holders: list[Player]) -> list[tuple[str, str, str, str, float, list[Player]]]:
    """(key, name, emoji, ability, priority, actors) for tonight."""
    out = []
    n = state.number
    for p in mechs(game):
        if not p.state["is_alive"]:
            continue
        name = game.role_of(p)["name"]
        if can_learn(game, p, n):
            out.append((f"mech_learn:{p.id}", name, "🤖", LEARN, 3 + 0.1 * len(out), [p]))
        if active(p, n):
            rid = learned(p)
            if rid == "guard" and st(p).get("mech_shield_left", 0) > 0:
                out.append((f"mech_guard:{p.id}", name, "🛡", GUARD, 19.9, [p]))
            if rid == "witch" and st(p).get("mech_poison_left", 0) > 0:
                out.append((f"mech_poison:{p.id}", name, "🧪", POISON, 41, [p]))
            if rid == "psychic":
                out.append((f"mech_check:{p.id}", name, "🔍", CHECK, 51.5, [p]))
            if rid == "seer":
                out.append((f"mech_seer:{p.id}", name, "🔮", SEER, 50.5, [p]))
            if st(p).get("mech_awaken_left", 0) > 0:
                out.append((f"mech_awaken:{p.id}", name, "⚙", AWAKEN, 9.5, [p]))
    # 2024: the extra knife on the first night of a mechanical wolf's knife phase
    phase = knife_phase(game, holders)
    leader = ranked(game).get(phase) if phase in ("big", "small") else None
    if leader and leader.state["is_alive"] and learned_wolf(game, leader) and first_phase_night(game, phase, n):
        if not (phase == "small" and both_learned_wolf(game)):  # that small wolf already had the invincible knife
            out.append((f"mech_extra:{leader.id}", game.role_of(leader)["name"], "⚙", EXTRA, 9.5, [leader]))
    # 2024 night 2: each mechanical wolf learns what the other one learned (not whom)
    r = ranked(game)
    if n == 2 and len(r) == 2:
        out.append(("mech_info", "機械狼", "🤖", INFO, 3.9, [p for p in r.values() if p.state["is_alive"]]))
    return out


def info_text(game: Game, player: Player) -> str:
    other = other_mech(game, player)
    if other is None:
        return "🤖 沒有另一隻機械狼。"
    role = learned_role(game, other)
    what = role["name"] if role else "（沒有學習）"
    return f"🤖 另一隻機械狼（{game.role_of(other)['name']}）學到的身分是 **{what}**。"


def options(game: Game, state, actor: Player, ability: str, wolf_options) -> list[Player]:
    living = [p for p in game.players.values() if p.state.get("is_alive")]
    others = [p for p in living if p.id != actor.id]
    if ability == LEARN:
        return learn_options(game, actor)
    if ability in (AWAKEN, EXTRA):
        return [p for p in wolf_options if p.id != state.wolf_target]
    if ability == GUARD:
        return [p for p in living if p.id != st(actor).get("mech_last_guarded")]
    return others  # poison, checks


def finish(game: Game, state, ability: str, actor: Player) -> None:
    """A finished mechanical-wolf turn. 2024 learning is mandatory: no choice = a random player."""
    target = state.acts.get(ability, {}).get(actor.id)
    if ability == LEARN:
        if target is None and spec(game, actor)["learn"] == "FIRST_NIGHT":
            pool = learn_options(game, actor)
            target = random.choice(pool).id if pool else None
        if target is not None:
            learn(game, actor, game.players[target], state.number)
        elif st(actor).get("mech_must_relearn"):
            st(actor)["mech_must_relearn"] = False  # nobody left to relearn from: keep what it learned, no skill
    elif ability == AWAKEN and target is not None:
        st(actor)["mech_awaken_left"] = 0
    elif ability == POISON and target is not None:
        st(actor)["mech_poison_left"] = 0
    elif ability == GUARD:
        st(actor)["mech_last_guarded"] = target
        if target is not None:
            game.mech_shield = {target: actor.id}


def shield_blocks(game: Game, target: int, cause: str) -> bool:
    """The learned guard's shield on `target` tonight: blocks one death of a board-listed cause, then is gone."""
    guard_id = game.mech_shield.get(target)
    if guard_id is None or cause not in _settings(game)["mech_guard_shield_causes"]:
        return False
    if st(game.players[guard_id]).get("mech_shield_left", 0) <= 0:
        return False
    st(game.players[guard_id])["mech_shield_left"] = 0
    game.mech_shield = {}
    if game.night is not None:
        game.night.log.append(f"機械狼的守護擋下了 {game.players[target].seat}號 的{cause}，守護技能失效。")
    return True
