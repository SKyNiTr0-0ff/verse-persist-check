# Saved data for a small dungeon-crawler island, as first published (v1).
# Illustrative example written for verse-persist-check; not compiled in UEFN.

using { /UnrealEngine.com/Temporary/SpatialMath }

# Where gear can be equipped. Open, so new slots can be added after publishing.
equipment_slot<public> := enum<persistable><open>:
    Head
    Chest
    Weapon

# Difficulty picked by the player. Closed: this list is final once published.
difficulty<public> := enum<persistable><closed>:
    Casual
    Normal
    Heroic

<# A respawn point. Structs can never change after publishing, so this one
   only holds data whose shape is settled. #>
checkpoint<public> := struct<persistable>:
    Zone:int = 0
    Offset:vector3 = vector3{}

inventory_item<public> := class<final><persistable>:
    ItemId:string = ""
    Count:int = 0
    Slot:?equipment_slot = false

player_profile<public> := class<final><persistable>:
    Version:int = 1
    Coins:int = 0
    Difficulty:difficulty = difficulty.Normal
    LastCheckpoint:checkpoint = checkpoint{}
    Items:[]inventory_item = array{}
    BestTimes:[string]float = map{}

# One record per player, saved between sessions.
var Profiles:weak_map(player, player_profile) = map{}

# Total time played, in seconds.
var PlaySeconds:weak_map(player, int) = map{}
