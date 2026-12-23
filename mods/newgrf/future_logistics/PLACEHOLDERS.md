# Placeholder values

None of these numbers has been decided. They exist so the content works in game and can be
tested; change them in `future_logistics.nml` during the balance pass (roadmap phase 8) and
record the decision here.

| Item | Property | Placeholder | Notes |
|---|---|---|---|
| Cargo Drone | introduction date | 1 Jan 2020 | Gareth: modern technology from 2020 onwards |
| Cargo Drone | speed | 500 mph | Gareth, 23 December 2026 |
| Cargo Drone | capacity | 120 mail, or 60 goods | Gareth asked for "a lot more". Refits to mail and express cargo; no passengers |
| Cargo Drone | range | 80 tiles | Drone routes are 12–64 tiles |
| Cargo Drone | cost factor / running cost factor | 8 / 8 | About 7,000 to 8,500 profit a year against a price of about 11,500 (25-tile test route) |
| Cargo Drone | vehicle life / model life | 12 / 40 years | |
| Cargo Drone | graphics | handoff art, one view for all directions | `tools/make_vehicles.py` |
| Drone Port | available from | 2020 | |
| Drone Port | layout and graphics | 4×2, distribution tower and four pads, own 3D models | Moves like a helistation; at most three drones load at once |
| Drone Port | catchment / noise / maintenance | 4 / 1 / 10 | |
| Drones family | minimum market tier | town | Villages get no drone ports |
| Drones family | markets | mail | Freight by drone not enabled |
| Metro & Regional | drone adoption delay | 1 year | AeroLink's is 2 years, from its built-in rule |
| Hyperloop track (`HYPL`) | introduction date | 1 Jan 2030 | Capsules are due in August 2028, to be there when the pod arrives |
| Hyperloop track | speed limit / build cost / maintenance | 1100 km/h / 48 / 600 | Gareth: twice maglev, whose build cost is 24 |
| Hyperloop track | graphics | own 3D models | The tube takes the place of the overhead wire |
| Hyperloop Propulsion Pod | speed / power / weight | 1000 km/h / 12000 kW / 40 t | About 200,000 profit a year on a 100-tile test line |
| Hyperloop Propulsion Pod | cost factor / running cost factor | 160 / 150 | |
| Hyperloop capsules | capacity | 75 passengers / 60 mail | |
| Hyperloop vehicles | graphics | own 3D models | `tools/make_vehicles.py` |
| Hyperloop family | minimum market tier | city | |
| National Rail | hyperloop adoption delay | 5 years | Its built-in rule for any new rail family |
| Reusable Rocket | introduction date | 1 Jan 2025 |  |
| Reusable Rocket | speed / range | 3000 mph / unlimited | Gareth. Above 2040 mph needs the speed callback |
| Reusable Rocket | capacity | 200 passengers + 40 mail | Refits to passengers, mail, express and armoured cargo (goods, valuables), not bulk or piece goods |
| Reusable Rocket | cost factor / running cost factor | 250 / 200 | |
| Reusable Rocket | graphics | the handoff art, with a white nose | A helicopter-type aircraft, so it launches and lands vertically |
| Spaceport | available from / layout | 2025 / 5×4, two launch pads | Moves like a commuter airport |
| Spaceport | catchment / noise / maintenance | 6 / 20 / 60 | |
| Rockets family | minimum market tier / markets | city / passengers, mail, freight | |
| AeroLink / Integrated Logistics | rocket adoption delay | 2 years / 3 years (freight) | AeroLink's is its built-in rule for any new air family |
| Data Centre | layout and graphics | the handoff art, 4×4 flat tiles | Within 25 tiles of a town centre |
| Server Farm (data centre) | accepts / produces | goods, valuables, gold and diamonds, as far as the climate has them / nothing | Gareth's choice |
| Data Centre | funding cost multiplier | 255 (the maximum) | The handoff wants about £2 million and the most expensive building |
| Server Farm (data centre) | generation | none | Only companies found them (Gareth's choice) |
| Server Farm (data centre) | earnings of the founder | each unit earns what carrying it 100 tiles in 10 days pays, times 10 for goods and 50 for the others | Paid by the Established Rivals game script, `RATES` in `farms.nut`; the numbers are a first guess |
| Integrated Logistics | preferred market | tech | So it serves data centres first when it can reach them |

