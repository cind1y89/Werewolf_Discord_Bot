"""Tunable game constants. Change timings here."""

# Defaults for each game. The host can change the first two in the setup panel.
# The wolves have their own night time, since they have to talk it over.  
SOLO_ACTION_SECONDS = 45   # default night time: how long each role has to act
WOLF_ACTION_SECONDS = 90   # default night time for the wolf pack
SPEAKER_SECONDS = 60       # day: speaking time per player
NIGHT_SECONDS_CHOICES = (20, 30, 45, 60, 90, 120)   # night time: how long each role has to act
NIGHT_WOLF_SECONDS_CHOICES = (30, 45, 60, 90, 120, 180, 240)  # the wolves only
SPEAK_SECONDS_CHOICES = (30, 45, 60, 90, 120, 180, 0)  # 0 = unlimited: the speaker ends with 跳過
PANEL_TIMEOUT = 600        # how long a private panel stays clickable (a safety limit only)
DAY_VOTE_SECONDS = 60
SOUND_ENABLED = True       # play a soundboard sound with the 30 / 10 second reminders
SOUND_NAMES = {30: "ba dum tss", 10: "airhorn"}  # sound for each reminder: Discord default (or server) soundboard names
ALERT_SOUND = "airhorn"   # played when each day starts, and when someone uses a day skill (self-destruct, duel...)
RESUME_SOUND = "ba dum tss"  # played when the floor goes back to the interrupted speaker (a failed knight duel)
SOUND_JOIN_WAIT = 1.0      # seconds to wait after the bot moves to a voice channel before the sound
WARN_SECONDS = (30, 10)    # a reminder is posted when this many seconds are left (only if the time is longer)
HUNTER_SHOT_SECONDS = 45

DEAD_ROLE_DELAY = (6, 12)   # seconds to wait when a night role's player is dead (hides who is dead)
FAKE_ACT_DELAY = (1.5, 3.0)  # seconds before a test-mode bot player acts

# Sheriff election (警長競選)
SHERIFF_SIGNUP_SECONDS = 30      # time to choose 上警 / 不上警
SHERIFF_WITHDRAW_SECONDS = 20    # time for the candidates to 退水 after the campaign speeches
SHERIFF_DIRECTION_SECONDS = 20   # time for the sheriff to choose the speaking direction
SHERIFF_BADGE_SECONDS = 45       # time for a dead sheriff to hand over (or tear) the badge
