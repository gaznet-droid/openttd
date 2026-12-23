# Future Logistics: Starship

A NewGRF with a fully reusable rocket, **Starship**, and its **Starship Launch Site**, for the
rocket age of Future Logistics. It follows the Future Logistics tech format
([`docs/future_logistics/tech_format.md`](../../../docs/future_logistics/tech_format.md)) and the
community badge conventions, so rival companies find and adopt it with no change to the game.

It works on its own, or alongside the Future Logistics NewGRF
([`../future_logistics/`](../future_logistics/README.md)), whose Reusable Rocket and Spaceport
belong to the same `rocket` family. Starship is balanced as the top of the transport world: the
most expensive vehicle to buy and to run, the largest capacity (500 passengers and 120 mail) and
the most profit; the other numbers are placeholders. See [`PLACEHOLDERS.md`](PLACEHOLDERS.md).

The game ships with this NewGRF and the Future Logistics NewGRF and uses both in new games by
default: they are installed in the game's `newgrf` folder, and added to a new game's NewGRF list
when the configuration does not have one yet (the first run). Players can remove them in the
NewGRF settings.

## Contents

| Item | Kind | What it is |
|---|---|---|
| Starship | aircraft (large) | 500 passengers and 120 mail, or express and armoured cargo, between launch sites at 3000 mph, from 2035 (or 2020, by parameter) |
| Starship Launch Site | airport (5×4) | The launch complex from the handoff art: launch tower and mount, hangar and propellant tanks |

## How it fits the tech format

| Badge | On | Why |
|---|---|---|
| `fl_format/2` | both | Makes the `fl_` tags count |
| `fl_tech/rocket` | both | Joins the shared rocket family |
| `fl_family/rocket` and its `mechanic`, `market` and `min_tier` declarations | the GRF | Declares the family, so the package works without the Future Logistics NewGRF: built with `airport_pair`, for passengers, mail and freight, in cities and up |
| `fl_needs/launchpad` / `fl_provides/launchpad` | Starship / Launch Site | Starship only flies from airports that provide a launch pad: this launch site, or the Future Logistics Spaceport |
| `fl_role/passenger_intercity`, `fl_role/express`, `fl_role/freight_general` | Starship | The jobs it is declared for |
| `fl_tier/4` | Starship | Its place in the family |
| `fl_id/starship`, `fl_id/starship_launch_site` | both | Stable names for code and the console (`future_logistics_tech find starship`) |
| `role/passenger`, `role/mail`, `role/freight`, `power/rocket` | Starship | The shared classes other NewGRFs, AIs and the purchase list filter read |

No rival rules are added: AeroLink's built-in rule for any new air family adopts the rocket
family two years after it arrives. Other NewGRFs can add rules with
`fl_profile/<profile>/adopt/rocket/...`.

The launch site's movement comes from the country airport. The first NewGRF airport based on a
built-in airport replaces it, so the package defines an unchanged copy of the country airport
before the launch site, and players keep the country airport (the Future Logistics NewGRF copies
the city airport and helistation, not this one).

## Graphics and animation

Made from the Corporate Infrastructure handoff art (`../future_logistics/art/originals/`) by
[`tools/make_sprites.py`](tools/make_sprites.py), with 32-bit sprites at normal, 2× and 4× zoom. The exhaust comes from the Future Logistics NewGRF's tools.

- **Launch and landing.** Starship is a helicopter-type aircraft, so it rises straight up from the
  launch mount and comes straight back down onto it. The game itself does this at three different
  spots, none of them the mount: launches at (49, 27) or (53, 23), depending on the stand it came
  from, and landings at (52, 40), in sixteenths of a tile (measured in game). So near the ground the
  rocket's sprites are shifted from each spot onto the mount, and the shift fades to a common one by
  104 pixels up. There it tips over in steps, and it flies on its side, nose first, in the game's eight
  directions. Landing is the reverse: it comes down on its side and swings upright.
- **Seen only on the pad and in the air.** On the map the rocket is drawn as the helicopter's
  rotor, which the game redraws every tick while the engine runs; the body sprite is left blank,
  since the game only redraws it when the vehicle moves. So Starship appears standing in the
  mount's clamp when its engines light for take-off, climbs away, and on landing comes down onto
  the mount and is gone once its engines stop: it never drifts between the mount, the stands and
  the hangar. Vehicle windows, the depot and the purchase list show the rocket as usual.
- **Size and flame.** The rocket is the solid part of `rocket_idle.png`, 116 pixels tall at normal
  zoom, so standing in the clamp its nose reaches the tower's upper clamp arm. One sprite serves all
  eight directions. The flame and the exhaust cloud are drawn in layers around it (a sprite stack):
  the flame stops at the mount, and the cloud stays there and clears as the rocket climbs.
- **Launch site.** `spaceport_empty.webp`, scaled so that its long side is the layout's 4 tiles. It is only
  about 3.4 tiles deep, so the rest of the 5×4 layout, behind it, is a tank yard made of other pieces of the
  handoff art and small 3D models. The picture is cut into one piece per tile, each its tile's ground sprite,
  so the pieces rebuild it whatever order the tiles are drawn in. The hangar is the country airport's, at tile (3, 0).

Known limits: a rocket and its flame are taller than the 96 pixels the game allows for when it redraws part of
the screen, so the flame's tip can be cut off for a moment; the tower's upper pieces belong to a tile far below them, so they can be clipped when only part of
the screen is redrawn; and the rocket has no separate shadow sprite.

## Build

1. `python3 -m pip install nml==0.9.0`
2. `./build.sh` (set `NMLC` to use a particular `nmlc`).
3. To remake the sprites from the art: `python3 tools/make_sprites.py` (needs Pillow and numpy), then build.

The compiled `starship.grf` is committed; the integration suite fails if it no longer matches its
source.

## Tested

With the integration harness (`tests/future_logistics/integration.py`):

- On its own, in a 512×512 world in 2050, AeroLink opened Starship passenger and mail routes
  between launch sites on day zero, and every Starship served both of its launch sites over
  three months. `future_logistics_tech validate` reports no problems.
- With the Future Logistics NewGRF, `validate` reports no problems, there is one city airport
  whichever order the two are loaded in, and AeroLink chooses Starship over the Reusable Rocket.

In unmodified OpenTTD 16.0 on Linux, six Starships flew between two launch sites for 40 months. Screenshots of a
launch from each of the two spots and of landings show the rocket over the mount, and a game saved with version 2
opened with version 4.

## Use

In this fork it is already installed and on for new games. In other OpenTTD builds, put
`starship.grf` in `~/Documents/OpenTTD/newgrf/` and add it under NewGRF Settings before starting a
game. Starship arrives in 2035.
