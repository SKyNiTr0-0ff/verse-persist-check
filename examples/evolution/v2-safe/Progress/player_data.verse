# Saved data, v2 - an update that only uses documented safe evolutions.
# Illustrative example written for verse-persist-check; not compiled in UEFN.

using { /UnrealEngine.com/Temporary/SpatialMath }

# Open enum: new values may be added.
equipment_slot<public> := enum<persistable><open>:
    Head
    Chest
    Weapon
    Feet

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
    # Bumped so that code can tell v1 records from v2 records.
    Version:int = 2
    Coins:int = 0
    Difficulty:difficulty = difficulty.Normal
    LastCheckpoint:checkpoint = checkpoint{}
    Items:[]inventory_item = array{}
    BestTimes:[string]float = map{}
    # New fields need default values: older records load with these values.
    Gems:int = 0
    Titles:[]string = array{}

# Seasonal progress lives in a new persistent variable (3 of the 4 allowed).
season_record<public> := class<final><persistable>:
    Version:int = 1
    Season:int = 0
    Wins:int = 0

var Profiles:weak_map(player, player_profile) = map{}

var PlaySeconds:weak_map(player, int) = map{}

var Seasons:weak_map(player, season_record) = map{}
