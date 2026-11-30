# Gameplay code that uses the saved data. It is not persistable itself, so
# verse-persist-check ignores its changes.
# Illustrative example written for verse-persist-check; not compiled in UEFN.

using { /Fortnite.com/Devices }
using { /Verse.org/Simulation }

profile_device := class(creative_device):

    @editable
    CoinReward:int = 10

    OnBegin<override>()<suspends>:void =
        for (Player : GetPlayspace().GetPlayers()):
            EnsureProfile(Player)

    EnsureProfile(Player:player):void =
        if (not Profiles[Player]):
            if (set Profiles[Player] = player_profile{}) {}

    AddCoins(Player:player, Amount:int):void =
        if (Old := Profiles[Player]):
            Updated := player_profile:
                Version := 2
                Coins := Old.Coins + Amount
                Difficulty := Old.Difficulty
                LastCheckpoint := Old.LastCheckpoint
                Items := Old.Items
                BestTimes := Old.BestTimes
                Gems := Old.Gems
                Titles := Old.Titles
            if (set Profiles[Player] = Updated) {}
