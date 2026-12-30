The main types of blueprint are Mesh, Unit, Prop, Projectile, TrailEmitter,
Emitter, and Beam. They are all created during the sim launch process by passing
a table of values to their given function from within the scope of
`Blueprints.lua`, which for the most part is done from within separate `.bp`
files for each individual blueprint which `Blueprints.lua` seeks out and
executes. It searches the `/effects`, `/env`, `/meshes`, `/projectiles`,
`/props`, and `/units` folders of the base game, and **any and all files and
folders in active sim mods**.

## Source and ID
They are stored and referenced using their IDs derived from the source path of
the `.bp` file they are contained in, [as outlined here](201.1-—-Blueprint-IDs).
Non-`.bp` script-defined blueprints still need to define a source and ID,
although while the source needs to exist, it doesn't need to be unique and is
generally shared with a relevant 'parent' blueprint. For example mesh blueprints
[as outlined here](201.1-—-Blueprint-IDs#Long-ID's).

| Function              | [ID type](201.1-—-Blueprint-IDs) |
| --------------------- | -------------------------------- |
|`MeshBlueprint`        | Long ID                          |
|`UnitBlueprint`        | Short ID                         |
|`PropBlueprint`        | Backwards compatible ID          |
|`ProjectileBlueprint`  | Backwards compatible ID          |
|`TrailEmitterBlueprint`| Backwards compatible ID          |
|`EmitterBlueprint`     | Backwards compatible ID          |
|`BeamBlueprint`        | Backwards compatible ID          |

## Structure
As with `.lua` files, `.bp` files are plaintext files. A unit blueprint consists
of the relevant function, see above, called with a Lua table; the specification
of that blueprint. Lua tables consist of curly brackets `{ }` with entries
separated by commas `,`. The last entry can optionally have a comma after it.

If an entry doesn't contain an equals sign `=` defining the separation between
'key' and 'value' of that entry or cell, then the key is implicitly defined as a
number; sequentially continuing with non-`nil` values from the previous number
starting from 1. This difference is what separates the 'hash' part of the table
from the 'array' part; the array being the 1-onwards non-`nil` sequence, the
hash being everything else.

Explicitly defined keys can only contain alphanumeric characters and underscores
`a-zA-Z0-9_`, and can't start with a number, unless you surround the key with
square brackets `[]` and define it as a you would a value. For example `[1]=` or
`['0-hai']=`, however doing will requires you to reference them with that
bracketed value styling later, as is always the case with array number values.

The values of the cells can be a number, simple maths equation, string, Boolean,
another fully nested table, or the `Sound` function called with a table. Unlike
tables defined outside of this context, most other values will likely cause an
error since `.bp` files are heavily scope limited to keep them as pure data.

The most common reason for a `.bp` to not load is an error with commas, or an
error with not properly nested tables. The game log will issue a warning saying
that it failed to load the bp in this eventuality.

## Modification
There are two main ways to modify them; you can
[merge changes into individual blueprints](202.1-—-Blueprint-merge), or
[hook `Blueprints.lua` to change any number with scripts](202.2-—-Blueprints.lua-hook).
You can also create wholly new blueprints.
