# Placeholder values

None of these numbers has been decided. They exist so the content works in game and can be
tested; change them in `future_logistics.nml` during the balance pass (roadmap phase 8) and
record the decision here.

| Item | Property | Placeholder | Notes |
|---|---|---|---|
| Cargo Drone | introduction date | 1 Jan 2020 | Gareth: modern technology from 2020 onwards |
| Cargo Drone | speed | 160 km/h | |
| Cargo Drone | capacity | 16 (mail by default) | Refits to mail and express cargo; no passengers |
| Cargo Drone | range | 80 tiles | Drone routes are 12–64 tiles |
| Cargo Drone | cost factor / running cost factor | 8 / 8 | About 2,200 to 3,300 profit a year against a price of about 13,700 (test routes, 25 and 50 tiles) |
| Cargo Drone | vehicle life / model life | 12 / 40 years | |
| Cargo Drone | graphics | handoff art, one view for all directions | `tools/make_vehicles.py` |
| Drone Port | available from | 2020 | |
| Drone Port | layout and graphics | helistation (4×2, three pads) | Handoff art is 4×4 with four pads |
| Drone Port | catchment / noise / maintenance | 4 / 1 / 10 | |
| Drones family | minimum market tier | town | Villages get no drone ports |
| Drones family | markets | mail | Freight by drone not enabled |
| Metro & Regional | drone adoption delay | 1 year | AeroLink's is 2 years, from its built-in rule |
| Hyperloop track (`HYPL`) | introduction date | 1 Jan 2030 | Capsules are due in August 2028, to be there when the pod arrives |
| Hyperloop track | speed limit / build cost / maintenance | 1100 km/h / 2000 / 600 | A 113-tile line cost about 2.5 million in 2041 |
| Hyperloop track | graphics | plain rail | Tube art does not exist yet |
| Hyperloop Propulsion Pod | speed / power / weight | 1000 km/h / 12000 kW / 40 t | About 200,000 profit a year on a 100-tile test line |
| Hyperloop Propulsion Pod | cost factor / running cost factor | 160 / 150 | |
| Hyperloop capsules | capacity | 75 passengers / 60 mail | |
| Hyperloop vehicles | graphics | own 3D models | `tools/make_vehicles.py` |
| Hyperloop family | minimum market tier | city | |
| National Rail | hyperloop adoption delay | 5 years | Its built-in rule for any new rail family |
| Reusable Rocket | introduction date | 1 Jan 2025 |  |
| Reusable Rocket | speed / range | 1800 km/h / unlimited | |
| Reusable Rocket | capacity | 200 passengers + 40 mail | Refits to passengers, mail, express and armoured cargo (goods, valuables), not bulk or piece goods |
| Reusable Rocket | cost factor / running cost factor | 250 / 200 | |
| Reusable Rocket | graphics | base-game Yate Haugan | Handoff rocket art not converted; vertical launch needs engine work |
| Spaceport | available from / layout | 2025 / city airport (6×6) | Handoff art is a 4×4 launch pad |
| Spaceport | catchment / noise / maintenance | 6 / 20 / 60 | |
| Rockets family | minimum market tier / markets | city / passengers, mail, freight | |
| AeroLink / Integrated Logistics | rocket adoption delay | 2 years / 3 years (freight) | AeroLink's is its built-in rule for any new air family |
| Data Centre | layout and graphics | temperate bank (in towns) | Handoff art is a 4×4 tower site |
| Data Centre | accepts / produces | valuables, gold or diamonds / nothing | The handoff says "gold from banks"; which bank cargo per climate is open |
| Data Centre | funding cost multiplier | 255 (the maximum) | The handoff wants about £2 million and the most expensive building |
| Data Centre | generation | 3 at map generation, 2 later | None before 2020 |
| Data Centre | revenue bonus | not implemented | Needs game code and an agreed formula (handoff decision 4) |
| Integrated Logistics | preferred market | tech | So it serves data centres first when it can reach them |

