"""Constants mirrored from the AutoStyria phBot plugin (autostyria_only.py).

Every value here is copied from the plugin source, so the board reads exactly
what the plugin writes. Each line names the plugin constant and the line number
in the source the board was built against: plugin pVersion "9.7.2", file
autostyria_only.py (243,549 bytes, modified 2026-12-13). If the plugin changes,
these are the values to re-check first.
"""

PLUGIN_SOURCE = "autostyria_only.py"
PLUGIN_VERSION = "9.7.2"          # pVersion = "9.7.2"  (L37)

# --- file and directory names, all relative to the phBot Config directory ----
# plugin L475-485
SCHEDULE_MODE_FILENAME = "AutoParty_ScheduleMode.txt"       # SCHEDULE_MODE_OVERRIDE_FILENAME
MAIN_PROFILE_FILENAME = "AutoStyria_MainProfile.txt"        # MAIN_PROFILE_OVERRIDE_FILENAME
SWITCH_COMMAND_FILENAME = "AutoStyria_SwitchCommand.json"   # SWITCH_COMMAND_FILENAME
RELOAD_COMMAND_FILENAME = "AutoStyria_ReloadCommand.json"   # RELOAD_COMMAND_FILENAME
FLEET_STATUS_DIRNAME = "AutoStyria_FleetStatus"             # FLEET_STATUS_DIRNAME
LAMP_CONFIG_FILENAME = "AutoStyria_LampConfig.json"         # LAMP_CONFIG_FILENAME
LAMP_STATUS_DIRNAME = "AutoStyria_LampStatus"               # LAMP_STATUS_DIRNAME
JOB_SCHEDULE_FILENAME = "AutoStyria_JobSchedule.json"       # JOB_SCHEDULE_FILENAME, L482

# --- timing windows ---------------------------------------------------------
SWITCH_COMMAND_MAX_AGE_SEC = 180.0        # SWITCH_COMMAND_MAX_AGE_SEC (L492)
FLEET_STATUS_ACTIVE_WINDOW_SEC = 240.0    # FLEET_STATUS_ACTIVE_WINDOW_SEC (L507)
LAMP_STATUS_FRESH_SEC = 600.0             # GenieLampEngine._read_fresh_statuses (L5328)

# --- roster: one <Server>_<Char>.N.json per account (plugin L3644-3650) -----
ROSTER_SUFFIX = ".N.json"
JOB_PROFILE_SUFFIXES = (".Job.json", ".J.json")   # a farm character has one of these

# --- per-character settings, AutoStyria/AutoStyria_<Server>_<Char>.json -----
# getStyriaPath() (L4832) and getStyriaConfig() (L4840)
STYRIA_SETTINGS_DIRNAME = "AutoStyria"
STYRIA_SETTINGS_PREFIX = "AutoStyria"

# --- fleet status record vocabulary (FleetStatusTracker) --------------------
# op            "switch" | "reload"                    (report() call sites L4000-4392)
# status        done | in_progress | failed | skipped
RECORD_STATUSES = ("done", "in_progress", "failed", "skipped")

# step values written for a switch: the ProfileSwitchState enum (L3852-3860)
SWITCH_STEPS = (
    "WAIT_STAGGER",
    "STEP_1_STOP_BOT",
    "STEP_2_RETURN_TOWN",
    "STEP_3_LEAVE_PARTY",
    "STEP_4_LOAD_PROFILE",
    "STEP_5_CONFIRM_SUIT",
    "STEP_6_START_BOT",
)
# terminal / marker steps the engine writes outside the enum
STEP_DONE = "DONE"                  # L4344, L4389
STEP_ALREADY_ACTIVE = "AlreadyActive"  # L4055, L4064
STEP_ABORTED = "ABORTED"            # L4007
STEP_IN_STYRIA = "InStyria"         # L4039
STEP_STALL = "Stall"                # L4043
STEP_BUSY = "Busy"                  # L4384

# FleetStatusTracker._STEP_SHORT_LABELS (L3616-3624)
STEP_SHORT_LABELS = {
    "WAIT_STAGGER": "Queue",
    "STEP_1_STOP_BOT": "Stop",
    "STEP_2_RETURN_TOWN": "Town",
    "STEP_3_LEAVE_PARTY": "Party",
    "STEP_4_LOAD_PROFILE": "Profile",
    "STEP_5_CONFIRM_SUIT": "Suit",
    "STEP_6_START_BOT": "Start",
}

# --- lamp status record vocabulary (GenieLampEngine) ------------------------
# _state (L5037)
LAMP_STATES = (
    "IDLE",
    "ENTERING_TOWN",
    "ENTERING_SWITCH",
    "FARMING",
    "EXITING_TOWN",
    "EXITING_SWITCH",
)
# quest_state (L5255-5278)
LAMP_QUEST_STATES = ("WAITING_ACCEPT", "FARMING", "DONE")

# --- schedule mode / main profile vocabularies -----------------------------
# _read_schedule_mode_override (L540-556): file text is matched case-insensitively
SCHEDULE_MODE_SUMMER = "summer"
SCHEDULE_MODE_WINTER = "winter"
SCHEDULE_MODE_AUTO_DST = "auto_dst"
# _read_main_profile_override (L592-607): "n" -> N, "job"/"j" -> Job
MAIN_PROFILE_N = "N"
MAIN_PROFILE_JOB = "Job"

# The board's own values, not the plugin's.
# How much of one unreadable file to quote in a note.
MAX_ERROR_CHARS = 160
# How far ahead of the reader's clock a record may claim to be before the board
# stops trusting it. The plugin timestamps with time.time() on the same machine,
# so a record from the future means a clock change or a replayed --now, not
# "this bot is doing great".
FUTURE_SKEW_TOLERANCE_SEC = 300.0
