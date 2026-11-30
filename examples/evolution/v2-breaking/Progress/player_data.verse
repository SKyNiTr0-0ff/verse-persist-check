# Saved data, v2 - an update that would break players' saved data.
# Illustrative example written for verse-persist-check; not compiled in UEFN.

using { /UnrealEngine.com/Temporary/SpatialMath }

equipment_slot<public> := enum<persistable><open>:
    Head
    Chest
    Weapon
    Feet

difficulty<public> := enum<persistable><closed>:
    Casual
    Normal
    Heroic
    Nightmare

<# A respawn point. Structs can never change after publishing, so this one
   only holds data whose shape is settled. #>
checkpoint<public> := struct<persistable>:
    Zone:int = 0
    Offset:vector3 = vector3{}
    Rotation:float = 0.0

inventory_item<public> := class<final><persistable>:
    ItemId:string = ""
    Count:int = 0
    Slot:?equipment_slot = false

player_profile<public> := class<final><persistable>:
    Version:int = 1
    Coins:float = 0.0
    Gems:int
    Difficulty:difficulty = difficulty.Normal
    LastCheckpoint:checkpoint = checkpoint{}
    Items:[]inventory_item = array{}

# One record per player, saved between sessions.
var Profiles:weak_map(player, player_profile) = map{}

# Total time played, now in fractional seconds.
var PlaySeconds:weak_map(player, float) = map{}
