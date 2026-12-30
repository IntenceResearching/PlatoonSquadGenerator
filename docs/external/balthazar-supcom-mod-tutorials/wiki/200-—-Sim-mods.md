A sim mod, short for simulation modification, is any mod that exists within the
native mod loader architecture that doesn't have `ui_only` set to `true` in its
[`mod_info.lua`](101-—-Mod_info) file. They can affect both the game simulation
and the user interface and are required to be enabled by every participating
client; players and observers, in contrast to UI mods which are restricted to
only affecting the UI and can be separately used by any participant.

Since both kinds are loaded after scenario settings are defined and the match is
launched they can't modify the lobby or anything before that point, mods that do
so are generally called client mods, and require changing the base files, or
changing which files the game loads. A seeming exception to this is specific
lobbies such as with FAF or LEM which pull data from mods for purposes such as
displaying additional scenario options, however this is done at the whim of the
lobby, not the mod.

## Topics
201. [Blueprints](201-—-Blueprints)
     1. [Blueprint IDs](201.1-—-Blueprint-IDs)
     2. [Unit size](201.2-—-Unit-size)
202. Modding blueprints
     1. [Blueprint merge](202.1-—-Blueprint-merge)
     2. [Blueprints.lua hook](202.2-—-Blueprints.lua-hook)
