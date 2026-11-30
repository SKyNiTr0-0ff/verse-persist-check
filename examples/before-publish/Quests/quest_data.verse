# Saved data of a quest island that has NOT been published yet.
# Run `vpcheck lint` on it: several choices here can never be undone once
# the island is live. Illustrative example; not compiled in UEFN.

using { /Verse.org/Simulation }

# No <open> or <closed>: closed by default, so no quest state can ever be added.
quest_state := enum<persistable>:
    NotStarted
    Active
    Done

# A struct can never gain a field after publishing.
quest_progress := struct<persistable>:
    State:quest_state = quest_state.NotStarted
    Step:int = 0

hero_record := class<persistable>:
    var Level:int = 1
    Mentor:?agent = false
    Quests:[string]quest_progress = map{}
    Journal:[]string = array{}

var Heroes:weak_map(player, hero_record) = map{}

# A bare int: its type can never change after publishing.
var Gold:weak_map(player, int) = map{}

# Keyed by session: reset every round, never saved.
var RoundKills:weak_map(session, int) = map{}
