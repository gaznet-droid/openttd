/* GPL-2.0-only. A* route finder for roads, railways and shipping lanes. */

enum Mode { ROAD, RAIL, WATER }

/**
 * A search position is a tile plus the heading it was entered with. Railways also remember the
 * last turn, because two equal turns in a row would make a 90 degree bend.
 * Headings: 0 = x-1, 1 = y+1, 2 = x+1, 3 = y-1, so the opposite of d is (d + 2) & 3.
 */
class Finder {
    static MAX_BRIDGE = 8; ///< Longest bridge, in tiles between its ends.
    static HASTE = 140;    ///< Weight of the distance left to go. Above 100 finds a good route sooner rather than the best one later.

    mode = null;
    vehicle_type = null;
    step = null;    ///< Tile index change per heading.
    blocked = null; ///< Tiles that failed to build on an earlier try.
    crossings = true; ///< Whether railways may cross roads on the level.
    looked = 0;       ///< Positions looked at over all searches.
    dead_end = false; ///< Whether the last search ran out of ways to go.

    constructor(mode) {
        this.mode = mode;
        this.vehicle_type = mode == Mode.RAIL ? GSVehicle.VT_RAIL : GSVehicle.VT_ROAD;
        local width = GSMap.GetMapSizeX();
        this.step = [-1, width, 1, -width];
        this.blocked = {};
    }

    static function Heading(from, to) {
        local dx = GSMap.GetTileX(to) - GSMap.GetTileX(from);
        if (dx != 0) return dx < 0 ? 0 : 2;
        return GSMap.GetTileY(to) > GSMap.GetTileY(from) ? 1 : 3;
    }

    /** A road that a line heading this way can cross on the level. */
    function Crossable(tile, heading) {
        return this.crossings && GSRoad.IsRoadTile(tile) && !GSTile.IsStationTile(tile) && !GSRail.IsRailTile(tile)
            && !GSBridge.IsBridgeTile(tile) && !GSTunnel.IsTunnelTile(tile) && GSTile.GetSlope(tile) == GSTile.SLOPE_FLAT
            && !GSRoad.AreRoadTilesConnected(tile, tile + this.step[heading])
            && !GSRoad.AreRoadTilesConnected(tile, tile - this.step[heading]);
    }

    /** Clear land a new road or railway can stand on. */
    function Free(tile) {
        return GSTile.IsBuildable(tile) && !(tile in this.blocked) && !GSTile.IsSteepSlope(GSTile.GetSlope(tile))
            && (this.mode == Mode.ROAD || !GSRoad.IsRoadTile(tile));
    }

    /**
     * Find a route. Every script instruction here costs game time, so this trades some tidiness for speed.
     * @param starts Array of [tile, heading] the route may begin on.
     * @param goals Table of tile -> array of headings it may be entered with.
     * @param limit Most positions to look at.
     * @return Array of {tile, heading} from start to goal, or null; then dead_end tells whether there is no way at
     *   all, rather than none found in time. A gap between two tiles is a bridge or tunnel.
     */
    function Find(starts, goals, limit) {
        local target = null;
        foreach (tile, _ in goals) { target = tile; break; }
        local queue = GSPriorityQueue();
        local spent = {}, came = {}, done = {};
        foreach (s in starts) {
            local id = (s[0] << 5) | (s[1] << 3);
            spent[id] <- 0;
            came[id] <- -1;
            queue.Insert(id, 0);
        }
        local mode = this.mode, step = this.step;
        local distance = GSMap.DistanceManhattan, slope = GSTile.GetSlope, flat_slope = GSTile.SLOPE_FLAT;
        this.dead_end = true;
        while (!queue.IsEmpty()) {
            local id = queue.Pop();
            if (id in done) continue;
            done[id] <- true;
            this.looked++;
            if (--limit < 0) {
                this.dead_end = false;
                return null;
            }
            local tile = id >> 5;
            local heading = (id >> 3) & 3;
            local first = came[id] == -1;
            if ((tile in goals) && !first) {
                foreach (h in goals[tile]) if (h == heading) return this.Trace(id, came);
                continue;
            }
            local turn = (id >> 1) & 3;
            local after_bridge = (id & 1) != 0;
            local so_far = spent[id];
            local flat = mode == Mode.WATER || slope(tile) == flat_slope;
            /* A railway only curves on flat ground, off roads and bridges, and never the same way twice running. */
            local straight = first || after_bridge || (mode == Mode.RAIL && (!flat || GSRoad.IsRoadTile(tile)));
            for (local side = 0; side < 3; side++) {
                if (side != 0 && (straight || (mode == Mode.RAIL && side == turn))) continue;
                local h = side == 0 ? heading : side == 1 ? (heading + 1) & 3 : (heading + 3) & 3;
                local next = tile + step[h];
                local next_id = (next << 5) | (h << 3) | (mode == Mode.RAIL ? side << 1 : 0);
                if (next_id in done) continue;
                local is_goal = next in goals;
                local price = side == 0 ? 100 : 130;
                local free = true;

                if (mode == Mode.WATER) {
                    if (!is_goal && !GSTile.IsWaterTile(next)) continue;
                } else if (mode == Mode.ROAD) {
                    if (GSRoad.AreRoadTilesConnected(tile, next)) {
                        price = side == 0 ? 40 : 45;
                        free = false;
                        local end = GSBridge.IsBridgeTile(next) ? GSBridge.GetOtherBridgeEnd(next) : GSTunnel.IsTunnelTile(next) ? GSTunnel.GetOtherTunnelEnd(next) : next;
                        if (end != next) {
                            if (Finder.Heading(next, end) != h) continue;
                            price = 40 * distance(tile, end);
                            next_id = (end << 5) | (h << 3) | 1;
                            next = end;
                        }
                    } else {
                        if (tile in this.blocked) continue;
                        if (!first) {
                            if (GSBridge.IsBridgeTile(tile) || GSTunnel.IsTunnelTile(tile) || GSRoad.IsRoadStationTile(tile)) continue;
                            if (!after_bridge && GSRoad.CanBuildConnectedRoadPartsHere(tile, tile - step[heading], next) <= 0) continue;
                        }
                        if (!is_goal) {
                            free = this.Free(next);
                            if (!free && (!GSRoad.IsRoadTile(next) || GSRail.IsRailTile(next) || GSTile.IsStationTile(next) || GSBridge.IsBridgeTile(next)
                                || GSTunnel.IsTunnelTile(next) || (next in this.blocked))) continue;
                        }
                        if (!flat) price += 40;
                    }
                } else if (!is_goal) {
                    free = this.Free(next);
                    if (!free) {
                        if ((next in this.blocked) || !this.Crossable(next, h)) continue;
                        price += 300;
                    } else if (slope(next) != flat_slope) {
                        price += 30;
                    }
                }
                local total = so_far + price;
                if (!(next_id in spent) || spent[next_id] > total) {
                    spent[next_id] <- total;
                    came[next_id] <- id;
                    queue.Insert(next_id, total + Finder.HASTE * distance(next, target));
                }

                /* Bridge from the next tile over whatever is behind it. */
                if (side != 0 || !free || is_goal || mode == Mode.WATER) continue;
                local over = next + step[h];
                if ((over in goals) || this.Free(over) || GSRoad.IsRoadTile(next)) continue;
                for (local k = 2; k <= Finder.MAX_BRIDGE; k++) {
                    local far = next + k * step[h];
                    if (!GSMap.IsValidTile(far) || (far in goals)) break;
                    if (!this.Free(far) || GSRoad.IsRoadTile(far)) continue;
                    local far_id = (far << 5) | (h << 3) | 1;
                    if ((far_id in done) || this.BridgeType(next, far) == null) break;
                    total = so_far + 350 + 120 * k;
                    if (!(far_id in spent) || spent[far_id] > total) {
                        spent[far_id] <- total;
                        came[far_id] <- id;
                        queue.Insert(far_id, total + Finder.HASTE * distance(far, target));
                    }
                    break;
                }
            }
        }
        return null;
    }

    static function Trace(id, came) {
        local path = [];
        for (; id != -1; id = came[id]) path.append({tile = id >> 5, heading = (id >> 3) & 3});
        path.reverse();
        return path;
    }

    /** The fastest bridge that can be built between two tiles, or null. */
    function BridgeType(from, to) {
        local test = GSTestMode();
        local list = GSBridgeList_Length(GSMap.DistanceManhattan(from, to) + 1);
        list.Valuate(GSBridge.GetMaxSpeed);
        list.Sort(GSList.SORT_BY_VALUE, false);
        foreach (bridge, _ in list) {
            if (GSBridge.BuildBridge(this.vehicle_type, bridge, from, to)) return bridge;
        }
        return null;
    }
}
