# Future Logistics NewGRF

The technology that arrives over the decades in the Future Logistics game. Everything is
described with the shared tech format ([`docs/future_logistics/tech_format.md`](../../../docs/future_logistics/tech_format.md)),
so day-zero rivals and CorporateAI find and adopt it with no code naming it.

## Contents

| Item | What it is | Status |
|---|---|---|
| Drones (`fl_family/drone`) | Tech family, airport pair mechanic, mail market, town tier and up | Working |
| Cargo Drone (`fl_id/cargo_drone`) | Helicopter-type aircraft for mail and express cargo, from 2020 | Working; own graphics, from the handoff art |
| Drone Port (`fl_id/drone_port`) | Airport for drones, from 2020 | Working; own graphics, 4×2: a distribution tower and four pads, three of which can load at once (it moves like a helistation) |
| Hyperloop (`fl_family/hyperloop`) | Tech family on its own track type, rail line mechanic, passengers and mail, city tier and up | Working |
| Hyperloop Tube (`HYPL`, `fl_id/hyperloop_track`) | Track type, from 2030, no level crossings, compatible with nothing else | Working; own graphics: a guideway in a glass tube, with its own depots. Stations, bridges and tunnel mouths are the base game's |
| Propulsion Pod, Passenger and Mail Capsules | The pod pulls capsules, as a locomotive pulls wagons | Working; own graphics (`tools/make_vehicles.py`) |
| Rockets (`fl_family/rocket`) | Tech family, airport pair mechanic, passengers, mail and high-value freight, city tier and up | Working |
| Reusable Rocket (`fl_id/rocket`) | Fast aircraft that needs a launch pad, from 2025 | Working; own graphics. Lands on a pad, launches straight up, and goes to the hangar on a transporter |
| Spaceport (`fl_id/spaceport`) | Airport with a launch pad, from 2025 | Working; own graphics, 5×4 with two launch mounts and a landing pad for servicing (it moves like a commuter airport) |
| Server Farm (`fl_industry/data_centre`, `fl_market/tech`; data centre in the source) | Industry that only companies found, from 2020; it receives goods, valuables, gold or diamonds and earns money for its founder, whoever delivers | Working; own graphics (the handoff art), 4×4 flat tiles within 25 tiles of a town centre, one per town. The earnings need the [Established Rivals](../../gamescripts/EstablishedRivals/README.md) game script |

AeroLink adopts drones two years after they arrive (its rule for any new air family);
Metro & Regional adopts them for mail after one year (a rule in this NewGRF).
National Rail adopts hyperloop five years after it arrives (its rule for any new rail family).
AeroLink adopts rockets two years after they arrive; Integrated Logistics uses them for freight
after three years (a rule in this NewGRF).

## Dates and the standard game

This NewGRF, Starship and Corporate Infrastructure run in unmodified OpenTTD (checked in 16.0); only the
rival companies' use of the `fl_` badges needs the fork. Nothing arrives before 2020. The "Arrival of new
technology" parameter chooses between one after another (drones and data centres 2020, rockets 2025,
hyperloop 2030) and everything in 2020. In a game started more than two years before a vehicle's date,
OpenTTD delays its arrival by up to 17 months at random.

All numbers are placeholders until the balance pass; see [`PLACEHOLDERS.md`](PLACEHOLDERS.md).

Three handoff images are used here: the cargo drone, the data centre, and the drone port as the model for the
landing pads. Gareth's v0.1 package turns six of the images into decorative objects: see
[`../corporate_infrastructure/`](../corporate_infrastructure/README.md). The rocket and empty launch pad images are
used by [`../starship/`](../starship/README.md), a separate package in the same rocket family.

## Known limits

- Temperate maps seldom start with banks, so goods are the usual supply for server farms there.
  Trucks can reach town-centre industries, using town roads and
  drive-through stops on them, once there is cargo to carry.
- The distribution centre / cargo hub and parcels
  wait on decisions from the Corporate Infrastructure handoff (what "cargo" means, whether the
  hub creates or forwards cargo).

## Building

```sh
python3 -m pip install nml==0.9.0
./build.sh                 # or NMLC=/path/to/nmlc ./build.sh
```

The built `future_logistics.grf` is committed, because the integration tests load it; rebuild
and commit it after changing the source. Put it in your OpenTTD `newgrf/` folder and enable it
before starting a new game.

The graphics are made by two scripts, which need Pillow and numpy: `tools/make_vehicles.py` (drone, hyperloop
vehicles) and `tools/make_buildings.py` (everything else). The second also rewrites the sections of
`future_logistics.nml` between its "Made by tools/make_buildings.py" and "End of" marks, so do not edit those by hand.

## Notes for adding content

- The production level of a server farm holds its founder (100 plus the company number), because scripts cannot see who
  founded an industry. The Established Rivals game script relies on that and on the industry's number, 0.
- Tag every item with `fl_format/2` and its `fl_` tags, plus the shared `role/` and `power/`
  badges (tech_format.md, "Fitting in with community content").
- The first NewGRF airport based on a built-in airport replaces it in OpenTTD. This file
  therefore defines unchanged copies of the helistation and the commuter airport first, and the
  drone port and spaceport after them. Do the same for any other built-in airport type you
  base one on.
- Airports that only take helicopters (heliports, helistations, drone ports) serve routes of
  12 to 64 tiles in the planners; other airports serve 48 to 256.
- OpenTTD airports have at most three helipads, so only three drones load at a drone port at once. The fourth pad,
  outside the tower's door, is the one drones cross when they come out of the workshop. All four could work only with
  an engine change.
- Only drones and rockets are meant to use the drone port and spaceport. The game lets small aeroplanes land at the
  spaceport, where they would drive through its buildings.
- Version 3 changed the spaceport's size and base airport, so games saved with version 2 need the version 2 file.
  Version 4 only changes how the drone port and spaceport look, and opens version 3 games. So do versions 6 and 7.

## Art

The handoff art (`art/Corporate_Infrastructure_NewGRF_Handoff.md`) is concept art at about 1254×1254 pixels. The data
centre is cut from it into tiles. The spaceport is put together from pieces of it (launch towers and mounts, hangar, tanks,
terminal, offices), placed where the game lands and launches the rockets, and the rocket is the art's with a white nose. The
drone port, hyperloop, paving, dish and round tanks are 3D models with the same outlines and weathering.

The rocket's exhaust cloud stays on the pad: it is a layer of the rotor sprite, chosen by height above the ground.
There are no company colours yet.
