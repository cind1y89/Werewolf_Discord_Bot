"""One place where players die. Handles links (lovers, wolf beauty's charm, dream catcher)
and the wild child turning into a wolf when the role model dies. No Discord code."""
from __future__ import annotations

from .models import Game, Player


# A link only fires for some causes of the source's death (data: the wolf beauty's charm needs an
# exile or a hunter's shot; a poisoned wolf beauty does not take the charmed player with her).
from .mech import shield_blocks  # noqa: E402


def _settings(game: Game) -> dict:
    return {**game.data["rule_set"]["settings"], **game.rule_overrides}


def link_fires(game: Game, source: int, cause: str, source_causes: list[str], wolves_before: set[int]) -> bool:
    """Does this link take its target when `source` dies of `source_causes`? Lovers and the sleepwalker
    always do. The wolf beauty's charm follows the board: which causes of her death trigger it
    (wolf_beauty_charm_causes) and whether it still works when she was the last wolf (wolf_beauty_last_wolf_charm)."""
    if cause != "WOLF_BEAUTY_LINK":
        return True
    s = _settings(game)
    if not set(s["wolf_beauty_charm_causes"]) & set(source_causes):
        return False
    if not s["wolf_beauty_last_wolf_charm"] and not (wolves_before - {source}):
        return False  # she was already the last wolf
    return True


# Kills by a wolf's own skill that count like a wolf knife landing first: if one completes the wolves'
# condition, the wolves win even when the last wolf died in the same resolution. cause -> (setting, words)
WOLF_KILL_PRIORITY = {
    "WOLF_BEAUTY_LINK": ("wolf_beauty_charm_win_priority", "狼美人魅惑帶人"),
    "WHITE_WOLF_KING_EXPLODE": ("white_wolf_king_explode_win_priority", "白狼王自爆帶人"),
}


def note_wolf_kill_win(game: Game, target: int, cause: str) -> None:
    """Called just before `target` dies of `cause`. If that death completes the wolves' condition and the
    board rule for this kind of kill is on, remember it (game.wolf_kill_win) so the win beats a draw."""
    rule = WOLF_KILL_PRIORITY.get(cause)
    if rule is None or game.wolf_kill_win or not _settings(game)[rule[0]]:
        return
    from .win import wolf_win_reason  # here: win imports night, which imports this module
    living = [p for p in game.players.values() if p.state.get("is_alive")]
    if wolf_win_reason(game, living) is None and wolf_win_reason(game, [p for p in living if p.id != target]):
        game.wolf_kill_win = rule[1]


def charm_protects(game: Game, target: int, cause: str) -> bool:
    """Board rule (wolf_beauty_charm_immunity): the player a living wolf beauty has charmed is immune to `cause`."""
    if cause not in _settings(game)["wolf_beauty_charm_immunity"]:
        return False
    return any(t == target and c == "WOLF_BEAUTY_LINK" and game.players[b].state.get("is_alive")
               for b, t, c in game.links)


def delays_death(game: Game, player: Player, cause: str) -> bool:
    """The old rogue: some causes do not kill at once, the player dies when night falls."""
    role = game.role_of(player)
    for ab in (role or {}).get("abilities", []):
        for effect in ab["effects"]:
            if effect["type"] == "DELAY_DEATH_UNTIL_NIGHT" and cause in effect.get("causes", []):
                return True
    return False


def kill(game: Game, player_id: int) -> None:
    game.players[player_id].state["is_alive"] = False


def apply_deaths(
    game: Game,
    events: list[tuple[int, str]],
    extra_links: list[tuple[int, int, str]] | None = None,
    force: bool = False,
) -> list[tuple[int, list[str]]]:
    """Kill every (player, cause) in `events` who is alive, then everyone linked to them,
    again and again until no new deaths. Returns [(player id, [causes])] in death order.
    A player who dies twice in the same call keeps both causes. A death the role delays (old rogue)
    is parked in game.dusk_deaths and does not appear here, unless `force` (it is time to die)."""
    links = game.links + (extra_links or [])
    wolves_before = {p.id for p in game.players.values()
                     if p.state.get("is_alive") and p.state.get("faction") == "WEREWOLF"}
    deaths: dict[int, list[str]] = {}
    queue: list[int] = []
    for pid, cause in events:
        player = game.players[pid]
        if player.state["is_alive"] and not force and shield_blocks(game, pid, cause):
            continue  # a mechanical wolf's learned guard shield (one time)
        if player.state["is_alive"] and not force and delays_death(game, player, cause):
            if all(p != pid for p, _ in game.dusk_deaths):
                game.dusk_deaths.append((pid, cause))
        elif player.state["is_alive"]:
            note_wolf_kill_win(game, pid, cause)
            kill(game, pid)
            deaths[pid] = [cause]
            queue.append(pid)
        elif pid in deaths and cause not in deaths[pid]:
            deaths[pid].append(cause)  # a second cause in the same resolution
    while queue:
        src = queue.pop(0)
        for source, target, cause in links:
            if source == src and game.players[target].state["is_alive"]:
                if not link_fires(game, src, cause, deaths[src], wolves_before):
                    continue
                if charm_protects(game, target, cause):
                    continue  # e.g. the charmed sleepwalker survives the dream catcher's death
                note_wolf_kill_win(game, target, cause)
                kill(game, target)
                deaths[target] = [cause]
                queue.append(target)
    react_to_deaths(game, deaths)
    return list(deaths.items())


def react_to_deaths(game: Game, deaths: dict[int, list[str]]) -> None:
    """Wild child: when the role model dies, become a wolf (data: role dynamic_rules ROLE_MODEL_DIED,
    optionally only for some causes: `only_causes`)."""
    dead = set(deaths)
    for player in game.players.values():
        if not player.state["is_alive"]:
            continue
        model = player.state["custom_state"].get("role_model_id")
        if model is None or model not in dead:
            continue
        for rule in game.role_of(player).get("dynamic_rules", []):
            if rule["trigger"] != "ROLE_MODEL_DIED":
                continue
            only = rule.get("only_causes")
            if only and not (set(only) & set(deaths[model])):
                continue  # the model died some other way: the wild child stays good
            for effect in rule["effects"]:
                if effect["type"] == "CHANGE_FACTION":
                    player.state["faction"] = effect["faction"]
                elif effect["type"] == "SET_WIN_CONDITION":
                    player.state["win_condition"] = effect["win_condition"]
                elif effect["type"] == "SET_SEER_RESULT":
                    player.state["seer_result"] = effect["seer_result"]
                elif effect["type"] == "GRANT_ABILITY":
                    player.state["custom_state"]["joined_pack"] = True
            player.state["custom_state"]["role_model_id"] = None  # change happens only once
