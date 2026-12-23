/*
 * GPL-2.0-only. Builds one complete service at a time for a rival: stations, route, depot and vehicles.
 *
 * Each Build function returns a route table, or null when nothing suitable was found. Routes hold only
 * numbers and strings, because they are stored in the save game:
 *   kind, cargo, depot, a, b (order tiles), vehicles (IDs), name.
 */
class Builder {
    static TRIES = 3; ///< Site or route combinations to try before giving up on a pair.

    company = null;  ///< Company being built for.
    used = null;     ///< Towns and industries already served, by market, over all rivals.
    pax = null;
    mail = null;
    patience = 7000; ///< Railway positions this builder may still look at, so a hopeless map does not delay the game.

    constructor(company, used) {
        this.company = company;
        this.used = used;
        foreach (cargo, _ in GSCargoList()) {
            if (GSCargo.GetTownEffect(cargo) == GSCargo.TE_PASSENGERS) this.pax = cargo;
            if (GSCargo.GetTownEffect(cargo) == GSCargo.TE_MAIL) this.mail = cargo;
        }
    }

    function Build(kind) {
        switch (kind) {
            case "bus": return this.Bus();
            case "truck": return this.Truck();
            case "rail_pax": return this.RailTowns(false);
            case "hyperloop": return this.RailTowns(true);
            case "rail_freight": return this.RailFreight();
            case "air": return this.Air("air");
            case "drone": return this.Air("drone");
            case "rocket": return this.Air("rocket");
            case "ferry": return this.Ferry();
        }
        return null;
    }

    /*
     * Each service has one function that picks the places and one, ending in Between, that acts for the company.
     * They are separate because the company mode has to end before the next place is tried.
     */

    /* ---- Markets ---- */

    /** 0 village, 1 town, 2 city, 3 metropolis: how big a service the smaller end justifies. */
    static function Tier(population) {
        return population >= 4000 ? 3 : population >= 1500 ? 2 : population >= 500 ? 1 : 0;
    }

    /** Up to five pairs of towns not yet served in this market, biggest first. */
    function TownPairs(market, nearest, farthest, smallest) {
        local towns = GSTownList();
        towns.Valuate(GSTown.GetPopulation);
        towns.KeepAboveValue(smallest - 1);
        towns.Sort(GSList.SORT_BY_VALUE, false);
        local open = GSList();
        foreach (town, population in towns) {
            if (!((market + ":t" + town) in this.used)) open.AddItem(town, population);
        }
        open.Sort(GSList.SORT_BY_VALUE, false);
        local pairs = [];
        local taken = {};
        foreach (town, population in open) {
            if (town in taken) continue;
            local others = GSList();
            others.AddList(open);
            others.Valuate(GSTown.GetDistanceManhattanToTile, GSTown.GetLocation(town));
            others.KeepBetweenValue(nearest - 1, farthest + 1);
            others.Valuate(GSTown.GetPopulation);
            others.Sort(GSList.SORT_BY_VALUE, false);
            foreach (other, size in others) {
                if ((other in taken) || (Builder.PairKey(market, town, other) in this.used)) continue;
                taken[town] <- true;
                taken[other] <- true;
                pairs.append({a = town, b = other, tier = Builder.Tier(min(size, population))});
                break;
            }
            if (pairs.len() >= 5) break;
        }
        return pairs;
    }

    /** Up to five industry pairs with unserved cargo, most productive first. */
    function FreightPairs(market, nearest, farthest) {
        local sources = GSList();
        local found = {};
        foreach (industry, _ in GSIndustryList()) {
            if (GSIndustry.IsBuiltOnWater(industry)) continue;
            foreach (cargo, _ in GSCargoList_IndustryProducing(industry)) {
                local amount = GSIndustry.GetLastMonthProduction(industry, cargo);
                if (amount < 40 || ("freight:i" + industry + "/" + cargo) in this.used) continue;
                local key = (industry << 8) | cargo;
                sources.AddItem(key, amount);
            }
        }
        sources.Sort(GSList.SORT_BY_VALUE, false);
        local pairs = [];
        foreach (key, amount in sources) {
            local industry = key >> 8, cargo = key & 255;
            local targets = GSIndustryList_CargoAccepting(cargo);
            targets.Valuate(GSIndustry.GetDistanceManhattanToTile, GSIndustry.GetLocation(industry));
            targets.KeepBetweenValue(nearest - 1, farthest + 1);
            targets.RemoveItem(industry);
            targets.Sort(GSList.SORT_BY_VALUE, true);
            foreach (target, _ in targets) {
                if (GSIndustry.IsBuiltOnWater(target) || (Builder.PairKey(market, industry, target) in this.used)) continue;
                pairs.append({a = industry, b = target, cargo = cargo, amount = amount});
                break;
            }
            if (pairs.len() >= 5) break;
        }
        return pairs;
    }

    static function PairKey(market, a, b) { return market + ":" + min(a, b) + "-" + max(a, b); }

    /** Do not try this pair again: there is no way between them, or not one worth the search. */
    function GiveUpOn(market, pair) { this.used[Builder.PairKey(market, pair.a, pair.b)] <- true; }

    function UseTowns(market, pair) {
        this.used[market + ":t" + pair.a] <- true;
        this.used[market + ":t" + pair.b] <- true;
    }

    /** Councils get on well with an established company; without this, felling trees would close towns to it. */
    function Befriend(tile) {
        local town = GSTile.GetClosestTown(tile);
        if (GSTown.IsValidTown(town)) GSTown.ChangeRating(town, this.company, 1000);
    }

    static function TownsName(a, b) { return GSTown.GetName(a) + " - " + GSTown.GetName(b); }

    /** Tiles within a square around a point. */
    static function Around(centre, radius) {
        local x = GSMap.GetTileX(centre), y = GSMap.GetTileY(centre);
        local list = GSTileList();
        list.AddRectangle(GSMap.GetTileIndex(max(1, x - radius), max(1, y - radius)),
            GSMap.GetTileIndex(min(GSMap.GetMapSizeX() - 2, x + radius), min(GSMap.GetMapSizeY() - 2, y + radius)));
        return list;
    }

    /* ---- Vehicles ---- */

    static function Carries(engine, cargo) {
        return GSEngine.GetCargoType(engine) == cargo || GSEngine.CanRefitCargo(engine, cargo);
    }

    static function IsNamed(engine, words) {
        local name = GSEngine.GetName(engine);
        if (name == null) return false;
        foreach (word in words) if (name.find(word) != null) return true;
        return false;
    }

    /** Vehicles from the Future Logistics NewGRFs, which need their own airports or track. */
    static function IsFuture(engine) {
        return Builder.IsNamed(engine, ["Cargo Drone", "Starship", "Reusable Rocket", "Hyperloop"]);
    }

    /** The buildable engine with the highest score, or null. Score is a function(engine); 0 or less rejects. */
    static function Best(type, score) {
        local best = null, best_score = 0;
        foreach (engine, _ in GSEngineList(type)) {
            if (!GSEngine.IsBuildable(engine)) continue;
            local value = score(engine);
            if (value > best_score) { best = engine; best_score = value; }
        }
        return best;
    }

    /** Buy, order and start a fleet. Later vehicles share the first one's orders, and every other one starts at the far end. */
    function Fleet(route, engine, count, load_flags, unload_flags) {
        local first = GSVehicle.BuildVehicleWithRefit(route.depot, engine, route.cargo);
        if (!GSVehicle.IsValidVehicle(first)) return false;
        if (GSVehicle.GetCapacity(first, route.cargo) <= 0 || !GSOrder.AppendOrder(first, route.a, load_flags) || !GSOrder.AppendOrder(first, route.b, unload_flags)) {
            GSVehicle.SellVehicle(first);
            return false;
        }
        route.vehicles.append(first);
        for (local i = 1; i < count; i++) {
            local copy = GSVehicle.CloneVehicle(route.depot, first, true);
            if (!GSVehicle.IsValidVehicle(copy)) break;
            if (i % 2 == 1 && load_flags == unload_flags) GSOrder.SkipToOrder(copy, 1);
            route.vehicles.append(copy);
        }
        foreach (vehicle in route.vehicles) GSVehicle.StartStopVehicle(vehicle);
        return true;
    }

    static function Route(kind, cargo, name) {
        return {kind = kind, cargo = cargo, name = name, depot = -1, a = -1, b = -1, vehicles = []};
    }

    /* ---- Roads ---- */

    static function RoadEngine(cargo) {
        return Builder.Best(GSVehicle.VT_ROAD, function(engine) : (cargo) {
            if (!Builder.Carries(engine, cargo) || !GSEngine.CanRunOnRoad(engine, GSRoad.ROADTYPE_ROAD) || !GSEngine.HasPowerOnRoad(engine, GSRoad.ROADTYPE_ROAD)) return 0;
            if (GSRoad.GetRoadTramType(GSEngine.GetRoadType(engine)) != GSRoad.ROADTRAMTYPES_ROAD || GSEngine.IsArticulated(engine)) return 0;
            return GSEngine.GetMaxSpeed(engine) * max(1, GSEngine.GetCapacity(engine));
        });
    }

    /** Build a drive-through stop on one of the town's own streets. */
    static function TownStop(town, cargo) {
        local kind = GSRoad.GetRoadVehicleTypeForCargo(cargo);
        local radius = GSStation.GetCoverageRadius(kind == GSRoad.ROADVEHTYPE_BUS ? GSStation.STATION_BUS_STOP : GSStation.STATION_TRUCK_STOP);
        local list = Builder.Around(GSTown.GetLocation(town), 7);
        list.Valuate(GSRoad.IsRoadTile);
        list.KeepValue(1);
        list.Valuate(GSTile.IsStationTile);
        list.KeepValue(0);
        list.Valuate(GSTile.GetSlope);
        list.KeepValue(GSTile.SLOPE_FLAT);
        list.Valuate(GSTile.GetCargoAcceptance, cargo, 1, 1, radius);
        list.KeepAboveValue(7);
        list.Sort(GSList.SORT_BY_VALUE, false);
        local width = GSMap.GetMapSizeX();
        foreach (tile, _ in list) {
            foreach (step in [1, width]) {
                /* Only straight pieces, so the stop never blocks a junction. */
                if (!GSRoad.AreRoadTilesConnected(tile, tile + step) || !GSRoad.AreRoadTilesConnected(tile, tile - step)) continue;
                if (GSRoad.BuildDriveThroughRoadStation(tile, tile + step, kind, GSStation.STATION_NEW)) return tile;
            }
        }
        return null;
    }

    /** Build a drive-through stop on clear land from a list of tiles in reach of an industry. */
    static function IndustryStop(list, cargo, towards) {
        local kind = GSRoad.GetRoadVehicleTypeForCargo(cargo);
        list.Valuate(GSTile.IsBuildable);
        list.KeepValue(1);
        list.Valuate(GSRoad.IsRoadTile);
        list.KeepValue(0);
        list.Valuate(GSTile.GetSlope);
        list.KeepValue(GSTile.SLOPE_FLAT);
        list.Valuate(GSMap.DistanceManhattan, towards);
        list.Sort(GSList.SORT_BY_VALUE, true);
        local width = GSMap.GetMapSizeX();
        foreach (tile, _ in list) {
            local heading = Finder.Heading(tile, towards);
            local steps = heading % 2 == 0 ? [1, width] : [width, 1];
            foreach (step in steps) {
                if (!GSTile.IsBuildable(tile + step) || !GSTile.IsBuildable(tile - step)) continue;
                if (GSRoad.BuildDriveThroughRoadStation(tile, tile + step, kind, GSStation.STATION_NEW)) return tile;
            }
        }
        return null;
    }

    static function StopHeadings(tile) {
        local front = GSRoad.GetRoadStationFrontTile(tile);
        return abs(front - tile) == 1 ? [0, 2] : [1, 3];
    }

    /** Connect two drive-through stops by road, using the roads already there. Returns the path, or null. */
    static function Road(from, to) {
        local finder = Finder(Mode.ROAD);
        local starts = [];
        foreach (heading in Builder.StopHeadings(from)) starts.append([from, heading]);
        local goals = {};
        goals[to] <- Builder.StopHeadings(to);
        for (local attempt = 0; attempt < Builder.TRIES; attempt++) {
            local path = finder.Find(starts, goals, 4000);
            if (path == null) return null;
            local bad = Builder.LayRoad(finder, path);
            if (bad == null) return path;
            finder.blocked[bad] <- true;
        }
        return null;
    }

    /** Returns the tile that could not be built, or null when all is well. */
    static function LayRoad(finder, path) {
        for (local i = 1; i < path.len(); i++) {
            local a = path[i - 1].tile, b = path[i].tile;
            if (GSMap.DistanceManhattan(a, b) > 1) {
                local start = a + finder.step[path[i].heading];
                if (!GSBridge.IsBridgeTile(start) && !GSTunnel.IsTunnelTile(start)) {
                    local bridge = finder.BridgeType(start, b);
                    if (bridge == null || !GSBridge.BuildBridge(GSVehicle.VT_ROAD, bridge, start, b)) return start;
                }
                if (!GSRoad.AreRoadTilesConnected(a, start)) GSRoad.BuildRoad(a, start);
                if (!GSRoad.AreRoadTilesConnected(a, start)) return start;
            } else if (!GSRoad.AreRoadTilesConnected(a, b)) {
                GSRoad.BuildRoad(a, b);
                if (!GSRoad.AreRoadTilesConnected(a, b)) return b;
            }
        }
        return null;
    }

    /** Build a depot beside the route. */
    static function RoadDepot(finder, path) {
        local on_path = {};
        foreach (node in path) on_path[node.tile] <- true;
        for (local i = 1; i < path.len() - 1; i++) {
            local road = path[i].tile;
            if (GSTile.IsStationTile(road) || GSBridge.IsBridgeTile(road) || GSTunnel.IsTunnelTile(road) || GSRail.IsRailTile(road)) continue;
            foreach (step in finder.step) {
                local tile = road + step;
                if ((tile in on_path) || !GSTile.IsBuildable(tile) || GSRoad.IsRoadTile(tile)) continue;
                if (!GSRoad.BuildRoadDepot(tile, road)) continue;
                if (!GSRoad.AreRoadTilesConnected(tile, road)) GSRoad.BuildRoad(tile, road);
                if (GSRoad.AreRoadTilesConnected(tile, road)) return tile;
                GSRoad.RemoveRoadDepot(tile);
            }
        }
        return null;
    }

    /** Join two stops and put a fleet on the road; clears up the stops on failure. */
    function RoadService(route, engine, count, load_flags, unload_flags) {
        local path = Builder.Road(route.a, route.b);
        if (path != null) {
            local depot = Builder.RoadDepot(Finder(Mode.ROAD), path);
            if (depot != null) {
                route.depot = depot;
                if (this.Fleet(route, engine, count, load_flags, unload_flags)) return true;
                GSRoad.RemoveRoadDepot(depot);
            }
        }
        GSRoad.RemoveRoadStation(route.a);
        GSRoad.RemoveRoadStation(route.b);
        return false;
    }

    function Bus() {
        foreach (pair in this.TownPairs("bus", 15, 55, 150)) {
            local route = this.BusBetween(pair);
            if (route != null) return route;
            this.GiveUpOn("bus", pair);
        }
        return null;
    }

    function BusBetween(pair) {
        this.Befriend(GSTown.GetLocation(pair.a));
        this.Befriend(GSTown.GetLocation(pair.b));
        local company = GSCompanyMode(this.company);
        GSRoad.SetCurrentRoadType(GSRoad.ROADTYPE_ROAD);
        local engine = Builder.RoadEngine(this.pax);
        if (engine == null) return null;
        local route = Builder.Route("bus", this.pax, Builder.TownsName(pair.a, pair.b));
        local a = Builder.TownStop(pair.a, this.pax);
        if (a == null) return null;
        local b = Builder.TownStop(pair.b, this.pax);
        if (b == null) { GSRoad.RemoveRoadStation(a); return null; }
        route.a = a;
        route.b = b;
        if (!this.RoadService(route, engine, [2, 3, 5, 8][pair.tier], GSOrder.OF_NON_STOP_INTERMEDIATE, GSOrder.OF_NON_STOP_INTERMEDIATE)) return null;
        this.UseTowns("bus", pair);
        return route;
    }

    function Truck() {
        foreach (pair in this.FreightPairs("truck", 20, 70)) {
            local route = this.TruckBetween(pair);
            if (route != null) return route;
            this.GiveUpOn("truck", pair);
        }
        return null;
    }

    function TruckBetween(pair) {
        this.Befriend(GSIndustry.GetLocation(pair.a));
        this.Befriend(GSIndustry.GetLocation(pair.b));
        local company = GSCompanyMode(this.company);
        GSRoad.SetCurrentRoadType(GSRoad.ROADTYPE_ROAD);
        local engine = Builder.RoadEngine(pair.cargo);
        if (engine == null) return null;
        local radius = GSStation.GetCoverageRadius(GSStation.STATION_TRUCK_STOP);
        local route = Builder.Route("truck", pair.cargo, this.FreightName(pair));
        local a = Builder.IndustryStop(GSTileList_IndustryProducing(pair.a, radius), pair.cargo, GSIndustry.GetLocation(pair.b));
        if (a == null) return null;
        local accepting = GSTileList_IndustryAccepting(pair.b, radius);
        accepting.Valuate(GSTile.GetCargoAcceptance, pair.cargo, 1, 1, radius);
        accepting.KeepAboveValue(7);
        local b = Builder.IndustryStop(accepting, pair.cargo, GSIndustry.GetLocation(pair.a));
        if (b == null) { GSRoad.RemoveRoadStation(a); return null; }
        route.a = a;
        route.b = b;
        local count = max(2, min(8, pair.amount / 35));
        if (!this.RoadService(route, engine, count, GSOrder.OF_NON_STOP_INTERMEDIATE | GSOrder.OF_FULL_LOAD_ANY, GSOrder.OF_NON_STOP_INTERMEDIATE | GSOrder.OF_NO_LOAD)) return null;
        this.used["freight:i" + pair.a + "/" + pair.cargo] <- true;
        return route;
    }

    static function FreightName(pair) {
        return GSCargo.GetName(pair.cargo) + ", " + GSIndustry.GetName(pair.a) + " - " + GSIndustry.GetName(pair.b);
    }

    /* ---- Railways: one line, one train, a depot behind the first station ---- */

    /** The best track, locomotive and wagon for a cargo, or null. Small markets only get the simpler track types. */
    static function Consist(cargo, ranks, hyperloop) {
        local best = null, best_score = 0;
        local types = GSRailTypeList();
        types.Sort(GSList.SORT_BY_ITEM, true);
        foreach (type, _ in types) {
            local wagon = Builder.Best(GSVehicle.VT_RAIL, function(engine) : (cargo, type, hyperloop) {
                if (!GSEngine.IsWagon(engine) || !GSEngine.CanRunOnRail(engine, type) || !Builder.Carries(engine, cargo)) return 0;
                if (Builder.IsNamed(engine, ["Hyperloop"]) != hyperloop) return 0;
                return max(1, GSEngine.GetCapacity(engine));
            });
            if (wagon == null) continue;
            local limit = GSRail.GetMaxSpeed(type);
            local speed = function(engine) : (limit) {
                return limit > 0 ? min(limit, GSEngine.GetMaxSpeed(engine)) : GSEngine.GetMaxSpeed(engine);
            };
            local loco = Builder.Best(GSVehicle.VT_RAIL, function(engine) : (cargo, type, hyperloop, speed) {
                if (GSEngine.IsWagon(engine) || !GSEngine.HasPowerOnRail(engine, type) || !GSEngine.CanPullCargo(engine, cargo)) return 0;
                if (Builder.IsNamed(engine, ["Hyperloop"]) != hyperloop) return 0;
                return speed(engine) * 10 + min(3000, GSEngine.GetPower(engine)) / 10;
            });
            if (loco == null) continue;
            if (speed(loco) > best_score) {
                best = {type = type, loco = loco, wagon = wagon};
                best_score = speed(loco);
            }
            if (--ranks <= 0) break;
        }
        return best;
    }

    /** Up to three places for a terminus with its front tile in the list, trying the list's highest values first. */
    static function RailSites(list, length, towards) {
        local width = GSMap.GetMapSizeX();
        local steps = [-1, width, 1, -width];
        list.Sort(GSList.SORT_BY_VALUE, false);
        local sites = [];
        local test = GSTestMode();
        foreach (tile, _ in list) {
            if (!GSTile.IsBuildable(tile)) continue;
            local ahead = Finder.Heading(tile, towards);
            foreach (heading in [ahead, (ahead + 1) & 3, (ahead + 3) & 3]) {
                local step = steps[heading];
                local clear = true;
                for (local i = -1; i <= length && clear; i++) {
                    local t = tile - i * step;
                    clear = GSTile.IsBuildable(t) && !GSRoad.IsRoadTile(t) && !GSTile.IsCoastTile(t);
                }
                if (!clear) continue;
                local corner = step < 0 ? tile : tile - (length - 1) * step;
                local site = {front = tile, heading = heading, corner = corner, back = tile - (length - 1) * step, depot = tile - length * step, length = length,
                    track = heading % 2 == 0 ? GSRail.RAILTRACK_NE_SW : GSRail.RAILTRACK_NW_SE};
                if (!GSRail.BuildRailStation(corner, site.track, 1, length, GSStation.STATION_NEW)) continue;
                sites.append(site);
                break;
            }
            if (sites.len() >= Builder.TRIES) break;
        }
        return sites;
    }

    /**
     * Build a railway between two of the sites. Returns its two sites and how to undo it, or null.
     * Sites that are hemmed in show up in a short search, before time is spent on a long one.
     */
    function Railway(from, to) {
        local finder = Finder(Mode.RAIL);
        from = Builder.OpenSites(from, to);
        to = Builder.OpenSites(to, from);
        for (local attempt = 0; attempt < 2; attempt++) {
            if (from.len() == 0 || to.len() == 0) return null;
            local a = from[attempt % from.len()], b = to[attempt % to.len()];
            finder.blocked = {};
            /* Bridge roads if there is a way; fast trains on level crossings hit buses. */
            finder.crossings = attempt > 0;
            Builder.BlockSite(finder, a);
            Builder.BlockSite(finder, b);
            local goals = {};
            goals[b.front] <- [(b.heading + 2) & 3];
            local path = finder.Find([[a.front, a.heading]], goals, max(0, this.patience - finder.looked));
            if (path == null) continue;
            local undo = Builder.LayRailway(finder, a, b, path);
            if (undo != null) return {a = a, b = b, undo = undo};
        }
        this.patience -= finder.looked;
        return null;
    }

    static function BlockSite(finder, site) {
        for (local i = 1; i <= site.length; i++) finder.blocked[site.front - i * finder.step[site.heading]] <- true;
    }

    /** The sites a line can get away from, towards the first of the others. */
    static function OpenSites(sites, others) {
        local open = [];
        if (others.len() == 0) return open;
        foreach (site in sites) {
            local finder = Finder(Mode.RAIL);
            Builder.BlockSite(finder, site);
            local goals = {};
            goals[others[0].front] <- [0, 1, 2, 3];
            if (finder.Find([[site.front, site.heading]], goals, 120) != null || !finder.dead_end) open.append(site);
        }
        return open;
    }

    /** Returns what was built, for Undo, or null after clearing up a failure. */
    static function LayRailway(finder, a, b, path) {
        local undo = [];
        local ok = true;
        foreach (site in [a, b]) {
            if (ok) ok = GSRail.BuildRailStation(site.corner, site.track, 1, site.length, GSStation.STATION_NEW);
            if (ok) undo.append(["station", site.corner, site.back == site.corner ? site.front : site.back]);
        }
        if (ok) ok = GSRail.BuildRailDepot(a.depot, a.back);
        if (ok) undo.append(["tile", a.depot]);
        local ramp = true; // The first tile is the platform, which needs no track.
        for (local i = 1; i < path.len() && ok; i++) {
            local here = path[i - 1], next = path[i];
            local step = finder.step[next.heading];
            if (!ramp) {
                local before = here.tile - finder.step[here.heading];
                ok = GSRail.BuildRail(before, here.tile, here.tile + step);
                if (ok) undo.append(["rail", before, here.tile, here.tile + step]);
            }
            if (!ok) break;
            ramp = GSMap.DistanceManhattan(here.tile, next.tile) > 1;
            if (ramp) {
                local bridge = finder.BridgeType(here.tile + step, next.tile);
                ok = bridge != null && GSBridge.BuildBridge(GSVehicle.VT_RAIL, bridge, here.tile + step, next.tile);
                if (ok) undo.append(["bridge", next.tile]);
            }
        }
        if (ok) return undo;
        Builder.Undo(undo);
        return null;
    }

    static function Undo(undo) {
        while (undo.len() > 0) {
            local item = undo.pop();
            switch (item[0]) {
                case "station": GSRail.RemoveRailStationTileRectangle(item[1], item[2], false); break;
                case "rail": GSRail.RemoveRail(item[1], item[2], item[3]); break;
                case "bridge": GSBridge.RemoveBridge(item[1]); break;
                case "tile": GSTile.DemolishTile(item[1]); break;
            }
        }
    }

    /** Buy a train that fills the platform, and start it. */
    static function Train(route, consist, length, load_flags, unload_flags) {
        local train = GSVehicle.BuildVehicle(route.depot, consist.loco);
        if (!GSVehicle.IsValidVehicle(train)) return false;
        if (Builder.Carries(consist.loco, route.cargo) && GSEngine.GetCapacity(consist.loco) > 0) GSVehicle.RefitVehicle(train, route.cargo);
        while (true) {
            local wagon = GSVehicle.BuildVehicleWithRefit(route.depot, consist.wagon, route.cargo);
            if (!GSVehicle.IsValidVehicle(wagon)) break;
            if (!GSVehicle.MoveWagon(wagon, 0, train, GSVehicle.GetNumWagons(train) - 1)) { GSVehicle.SellVehicle(wagon); break; }
            if (GSVehicle.GetLength(train) > length * 16) {
                GSVehicle.SellWagon(train, GSVehicle.GetNumWagons(train) - 1);
                break;
            }
        }
        if (GSVehicle.GetCapacity(train, route.cargo) <= 0 || !GSOrder.AppendOrder(train, route.a, load_flags)
            || !GSOrder.AppendOrder(train, route.b, unload_flags) || !GSVehicle.StartStopVehicle(train)) {
            GSVehicle.SellWagonChain(train, 0);
            return false;
        }
        route.vehicles.append(train);
        return true;
    }

    function RailService(route, consist, length, from, to, load_flags, unload_flags) {
        GSRail.SetCurrentRailType(consist.type);
        local line = this.Railway(Builder.RailSites(from.list, length, to.centre), Builder.RailSites(to.list, length, from.centre));
        if (line == null) return false;
        route.depot = line.a.depot;
        route.a = line.a.front;
        route.b = line.b.front;
        if (Builder.Train(route, consist, length, load_flags, unload_flags)) return true;
        Builder.Undo(line.undo);
        return false;
    }

    static function RailTown(town, cargo) {
        local centre = GSTown.GetLocation(town);
        local list = Builder.Around(centre, 12);
        list.Valuate(GSTile.GetCargoAcceptance, cargo, 1, 1, GSStation.GetCoverageRadius(GSStation.STATION_TRAIN));
        list.KeepAboveValue(7);
        return {list = list, centre = centre};
    }

    function RailTowns(hyperloop) {
        local market = hyperloop ? "hyperloop" : "rail";
        foreach (pair in this.TownPairs(market, hyperloop ? 50 : 35, hyperloop ? 150 : 110, hyperloop ? 1500 : 500)) {
            local route = this.RailTownsBetween(pair, hyperloop, market);
            if (route != null) return route;
            this.GiveUpOn(market, pair);
            if (this.patience <= 0) break;
        }
        return null;
    }

    function RailTownsBetween(pair, hyperloop, market) {
        this.Befriend(GSTown.GetLocation(pair.a));
        this.Befriend(GSTown.GetLocation(pair.b));
        local company = GSCompanyMode(this.company);
        local consist = Builder.Consist(this.pax, hyperloop ? 64 : [1, 1, 2, 64][pair.tier], hyperloop);
        if (consist == null) return null;
        local length = [2, 3, 4, 5][pair.tier];
        local route = Builder.Route(hyperloop ? "hyperloop" : "rail_pax", this.pax, Builder.TownsName(pair.a, pair.b));
        if (!this.RailService(route, consist, length, Builder.RailTown(pair.a, this.pax), Builder.RailTown(pair.b, this.pax),
            GSOrder.OF_NON_STOP_INTERMEDIATE, GSOrder.OF_NON_STOP_INTERMEDIATE)) return null;
        this.UseTowns(market, pair);
        return route;
    }

    function RailFreight() {
        foreach (pair in this.FreightPairs("rail", 40, 130)) {
            local route = this.RailFreightBetween(pair);
            if (route != null) return route;
            this.GiveUpOn("rail", pair);
            if (this.patience <= 0) break;
        }
        return null;
    }

    function RailFreightBetween(pair) {
        this.Befriend(GSIndustry.GetLocation(pair.a));
        this.Befriend(GSIndustry.GetLocation(pair.b));
        local company = GSCompanyMode(this.company);
        local consist = Builder.Consist(pair.cargo, pair.amount >= 150 ? 2 : 1, false);
        if (consist == null) return null;
        local radius = GSStation.GetCoverageRadius(GSStation.STATION_TRAIN);
        local from = {list = GSTileList_IndustryProducing(pair.a, radius), centre = GSIndustry.GetLocation(pair.a)};
        local to = {list = GSTileList_IndustryAccepting(pair.b, radius), centre = GSIndustry.GetLocation(pair.b)};
        to.list.Valuate(GSTile.GetCargoAcceptance, pair.cargo, 1, 1, radius);
        to.list.KeepAboveValue(7);
        local length = pair.amount >= 200 ? 5 : pair.amount >= 100 ? 4 : 3;
        local route = Builder.Route("rail_freight", pair.cargo, this.FreightName(pair));
        if (!this.RailService(route, consist, length, from, to, GSOrder.OF_NON_STOP_INTERMEDIATE | GSOrder.OF_FULL_LOAD_ANY, GSOrder.OF_NON_STOP_INTERMEDIATE | GSOrder.OF_NO_LOAD)) return null;
        this.used["freight:i" + pair.a + "/" + pair.cargo] <- true;
        return route;
    }

    /* ---- Airlines ---- */

    /** The newest airport from a NewGRF with this shape. Scripts cannot see airport names, only their size and pads. */
    static function FutureAirport(width, height, pads) {
        for (local type = 127; type >= 10; type--) {
            if (GSAirport.IsValidAirportType(type) && GSAirport.GetAirportWidth(type) == width && GSAirport.GetAirportHeight(type) == height
                && GSAirport.GetAirportNumHelipads(type) == pads) return type;
        }
        return null;
    }

    /** What an air service flies and from which airports, or null when that is not available yet. */
    function AirPlan(kind, tier) {
        if (kind == "drone") {
            local type = Builder.FutureAirport(4, 2, 3);
            local engine = Builder.Best(GSVehicle.VT_AIR, function(e) { return Builder.IsNamed(e, ["Cargo Drone"]) ? 1 : 0; });
            return type == null || engine == null ? null : {airports = [type], engine = engine, cargo = this.mail, nearest = 15, farthest = 60, smallest = 500, fleet = tier + 1};
        }
        if (kind == "rocket") {
            local type = Builder.FutureAirport(5, 4, 0);
            local engine = Builder.Best(GSVehicle.VT_AIR, function(e) { return Builder.IsNamed(e, ["Starship"]) ? 1 : 0; });
            if (type == null || engine == null) {
                /* The spaceport is 5x4 with two pads; before version 3 of the NewGRF it was 6x6 without. */
                type = Builder.FutureAirport(5, 4, 2);
                if (type == null) type = Builder.FutureAirport(6, 6, 0);
                engine = Builder.Best(GSVehicle.VT_AIR, function(e) { return Builder.IsNamed(e, ["Reusable Rocket"]) ? 1 : 0; });
            }
            return type == null || engine == null ? null : {airports = [type], engine = engine, cargo = this.pax, nearest = 100, farthest = 400, smallest = 1500, fleet = 1};
        }
        /* Big jets only use long runways; small airports get small aircraft. */
        local airports = [];
        foreach (type in tier >= 3 ? [GSAirport.AT_INTERNATIONAL, GSAirport.AT_LARGE, GSAirport.AT_METROPOLITAN] : tier == 2 ? [GSAirport.AT_LARGE, GSAirport.AT_METROPOLITAN] : []) {
            if (GSAirport.IsValidAirportType(type)) airports.append(type);
        }
        local long_runway = airports.len() > 0;
        if (!long_runway) {
            foreach (type in [GSAirport.AT_COMMUTER, GSAirport.AT_SMALL, GSAirport.AT_LARGE]) if (GSAirport.IsValidAirportType(type)) airports.append(type);
        }
        local cargo = this.pax;
        local engine = Builder.Best(GSVehicle.VT_AIR, function(e) : (long_runway, cargo) {
            local plane = GSEngine.GetPlaneType(e);
            if (Builder.IsFuture(e) || plane == GSAirport.PT_HELICOPTER || (plane == GSAirport.PT_BIG_PLANE && !long_runway) || !Builder.Carries(e, cargo)) return 0;
            return GSEngine.GetCapacity(e) * min(1000, GSEngine.GetMaxSpeed(e));
        });
        if (airports.len() == 0 || engine == null) return null;
        return {airports = airports, engine = engine, cargo = cargo, nearest = min(80, GSMap.GetMapSizeX() / 4), farthest = 300, smallest = 500, fleet = tier + 1};
    }

    /** The smallest air service this company could open now. */
    function AirPlanFor(kind) {
        local company = GSCompanyMode(this.company);
        return this.AirPlan(kind, 1);
    }

    /** Build an airport for a town. Returns its tile, or null. */
    static function Airport(town, types, cargo) {
        foreach (type in types) {
            local w = GSAirport.GetAirportWidth(type), h = GSAirport.GetAirportHeight(type);
            local list = Builder.Around(GSTown.GetLocation(town), 16);
            list.Valuate(GSTile.IsBuildableRectangle, w, h);
            list.KeepValue(1);
            list.Valuate(GSTile.GetCargoAcceptance, cargo, w, h, GSAirport.GetAirportCoverageRadius(type));
            list.KeepAboveValue(15);
            list.Sort(GSList.SORT_BY_VALUE, false);
            foreach (tile, _ in list) if (GSAirport.BuildAirport(tile, type, GSStation.STATION_NEW)) return tile;
        }
        return null;
    }

    /** A tile of the airport that is not a hangar; an order to a hangar tile would be a depot visit. */
    static function Apron(corner) {
        local type = GSAirport.GetAirportType(corner);
        local list = GSTileList();
        list.AddRectangle(corner, corner + GSMap.GetTileIndex(GSAirport.GetAirportWidth(type) - 1, GSAirport.GetAirportHeight(type) - 1));
        foreach (tile, _ in list) if (GSAirport.IsAirportTile(tile) && !GSAirport.IsHangarTile(tile)) return tile;
        return corner;
    }

    function Air(kind) {
        local limits = this.AirPlanFor(kind);
        if (limits == null) return null;
        foreach (pair in this.TownPairs(kind, limits.nearest, limits.farthest, limits.smallest)) {
            local route = this.AirBetween(kind, pair);
            if (route != null) return route;
            this.GiveUpOn(kind, pair);
        }
        return null;
    }

    function AirBetween(kind, pair) {
        this.Befriend(GSTown.GetLocation(pair.a));
        this.Befriend(GSTown.GetLocation(pair.b));
        local company = GSCompanyMode(this.company);
        local plan = this.AirPlan(kind, pair.tier);
        if (plan == null) return null;
        local reach = GSEngine.GetMaximumOrderDistance(plan.engine);
        if (reach > 0 && GSOrder.GetOrderDistance(GSVehicle.VT_AIR, GSTown.GetLocation(pair.a), GSTown.GetLocation(pair.b)) > reach * 9 / 10) return null;
        local a = Builder.Airport(pair.a, plan.airports, plan.cargo);
        if (a == null) return null;
        local b = Builder.Airport(pair.b, plan.airports, plan.cargo);
        if (b == null) { GSAirport.RemoveAirport(a); return null; }
        local route = Builder.Route(kind, plan.cargo, Builder.TownsName(pair.a, pair.b));
        route.depot = GSAirport.GetHangarOfAirport(a);
        route.a = Builder.Apron(a);
        route.b = Builder.Apron(b);
        if (!this.Fleet(route, plan.engine, plan.fleet, GSOrder.OF_NONE, GSOrder.OF_NONE)) {
            GSAirport.RemoveAirport(a);
            GSAirport.RemoveAirport(b);
            return null;
        }
        this.UseTowns(kind, pair);
        return route;
    }

    /* ---- Ferries ---- */

    /** Build a dock for a town. Returns [dock tile, water tile in front, heading out], or null. */
    static function Dock(town, cargo) {
        local list = Builder.Around(GSTown.GetLocation(town), 14);
        list.Valuate(GSTile.IsCoastTile);
        list.KeepValue(1);
        list.Valuate(GSTile.GetCargoAcceptance, cargo, 1, 1, GSStation.GetCoverageRadius(GSStation.STATION_DOCK));
        list.KeepAboveValue(7);
        list.Sort(GSList.SORT_BY_VALUE, false);
        local width = GSMap.GetMapSizeX();
        local steps = [-1, width, 1, -width];
        foreach (tile, _ in list) {
            if (!GSMarine.BuildDock(tile, GSStation.STATION_NEW)) continue;
            /* A dock is two tiles: the shore, and one tile out to sea. */
            for (local h = 0; h < 4; h++) {
                local sea = tile + steps[h];
                if (GSMarine.IsDockTile(sea) && GSStation.GetStationID(sea) == GSStation.GetStationID(tile)
                    && GSTile.IsWaterTile(sea + steps[h])) return [tile, sea + steps[h], h];
            }
            GSMarine.RemoveDock(tile);
        }
        return null;
    }

    function Ferry() {
        foreach (pair in this.TownPairs("ferry", 20, 80, 300)) {
            local route = this.FerryBetween(pair);
            if (route != null) return route;
            this.GiveUpOn("ferry", pair);
        }
        return null;
    }

    function FerryBetween(pair) {
        this.Befriend(GSTown.GetLocation(pair.a));
        this.Befriend(GSTown.GetLocation(pair.b));
        local company = GSCompanyMode(this.company);
        local cargo = this.pax;
        local engine = Builder.Best(GSVehicle.VT_WATER, function(e) : (cargo) {
            return Builder.Carries(e, cargo) ? GSEngine.GetMaxSpeed(e) * max(1, GSEngine.GetCapacity(e)) : 0;
        });
        if (engine == null) return null;
        local a = Builder.Dock(pair.a, cargo);
        if (a == null) return null;
        local b = Builder.Dock(pair.b, cargo);
        if (b == null) { GSMarine.RemoveDock(a[0]); return null; }
        local route = Builder.Route("ferry", cargo, Builder.TownsName(pair.a, pair.b));
        route.a = a[0];
        route.b = b[0];
        local goals = {};
        goals[b[1]] <- [0, 1, 2, 3];
        local path = Finder(Mode.WATER).Find([[a[1], a[2]]], goals, 5000);
        local depot = null;
        if (path != null) {
            /* Beside the lane, near the first dock, so the depot never blocks it. */
            for (local i = 2; i < min(12, path.len() - 1) && depot == null; i++) {
                local step = Finder(Mode.WATER).step[(path[i].heading + 1) & 3];
                foreach (side in [step, -step]) {
                    local tile = path[i].tile + side;
                    if (GSMap.IsValidTile(tile + side) && GSMarine.BuildWaterDepot(tile + side, tile)) { depot = tile + side; break; }
                }
            }
        }
        if (depot != null) {
            route.depot = depot;
            if (this.Fleet(route, engine, [1, 2, 2, 3][pair.tier], GSOrder.OF_NONE, GSOrder.OF_NONE)) {
                this.UseTowns("ferry", pair);
                return route;
            }
            GSMarine.RemoveWaterDepot(depot);
        }
        GSMarine.RemoveDock(a[0]);
        GSMarine.RemoveDock(b[0]);
    }
}
