# Established Rivals

A game script for the standard, unmodified OpenTTD (tested on 16.0; written for the version 15 script
interface). When a new single-player game starts, up to four rival companies already have working networks,
and you are the newcomer. It is the old day-zero mod redone without changing the game.

| Rival | What it runs |
|---|---|
| National Rail & Freight | Passenger and goods railways, later hyperloop |
| AeroLink | Airlines, drones, rockets |
| Metro & Regional | Buses, local railways, ferries |
| Integrated Logistics | Lorries, goods railways, airlines |

The head start grows with the population of the world. A page called "Your rivals" in the story book lists every route, with
a button to go and look at it. Afterwards the script keeps running the companies: it adds vehicles where cargo waits, sells
what loses money, renews old vehicles, opens new routes when a company can afford them and takes up new technology.

Drones, rockets and hyperloop need the Future Logistics NewGRFs (`mods/newgrf/`); without them the rivals use ordinary vehicles.

## Server farms

The Future Logistics NewGRF (version 5 or later) has a server farm that only companies can found. Every month this script
pays the founder for all goods, valuables, gold and diamonds that any company delivered to it. The company that delivers
still gets its normal payment.

- Each unit earns what the game would pay to carry it 100 tiles in 10 days, times 10 for goods and times 50 for valuables,
  gold and diamonds. This follows inflation. A setting halves or doubles it.
- The money counts as income. The game has no income line for industries, so it is on the Ships line of the finances window.
- The window of the server farm shows its founder and what it earned.
- When a company is bought, its server farms go to the buyer. When it goes bankrupt, they earn nothing any more.

## Installing

On a Mac, OpenTTD keeps add-ons in `Documents/OpenTTD`.

1. Put the `EstablishedRivals` folder in `Documents/OpenTTD/game`, and the `RivalSeat` folder in `Documents/OpenTTD/ai`.
   Make those two folders if they are not there.
2. Start OpenTTD and click New Game. In the world generation window, click Game Script Settings, then Select Game Script,
   and pick EstablishedRivals. The number of rivals, the size of the head start and the speed of growth are set there too.
3. If you have other AIs installed, also click AI Settings, set the maximum number of competitors to 4 and pick RivalSeat
   for each. Otherwise the game picks an AI at random; if that AI starts building, this script leaves the company to it.
4. Generate the world. The game is paused while the rivals build, usually for 10 to 30 seconds, and starts by itself.
   A large head start on a big map can take a couple of minutes.

## Why there is a second file

OpenTTD only lets AIs open companies. `RivalSeat` (`mods/ai/RivalSeat`) is an AI that does nothing, so the game script can
run the company. The game script also works without it, because the game then uses its own stand-in, but the game opens an
error window saying that no AI was found, which you have to close.

## Limits

- Single-player only: the head start is built while the game is paused, which network games do not allow.
- A railway is one line with one train. A rival grows by opening more lines, not by adding trains.
- Scripts cannot see the names of airports from NewGRFs, so the drone port and launch sites are recognised by their shape.
- A game saved while the rivals are still building keeps only what they had built by then.

## Files

`finder.nut` finds routes for roads, railways and ships; `builder.nut` builds one service at a time; `farms.nut` pays the
founders of server farms; `main.nut` holds the
rivals, the head start and the running afterwards. Rival names, characters and plans are in `PROFILES` in `main.nut`.
