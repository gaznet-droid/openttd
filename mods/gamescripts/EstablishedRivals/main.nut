/*
 * GPL-2.0-only. Established Rivals.
 *
 * Before the calendar moves, this script opens the rival companies, builds each of them a working
 * network that suits its character and the size of the world, and tells the player who they are up
 * against. Afterwards it runs those companies: it adds vehicles where cargo waits, sells what loses
 * money, renews old vehicles, opens new routes and takes up new technology. It also pays the founders of server farms.
 *
 * OpenTTD does not let a game script open a company, so the RivalSeat AI holds each place. Without it the game's own
 * stand-in does the same, but the game opens an error window about the missing AI.
 */
require("finder.nut");
require("builder.nut");
require("farms.nut");

class EstablishedRivals extends GSController {
    static PROFILES = [
        {name = "National Rail & Freight", about = "Railways between cities and from the mines.", president = "S. Coaker",
            plan = ["rail_freight", "rail_pax", "rail_freight", "hyperloop"], fallback = "truck"},
        {name = "AeroLink", about = "Airlines, and first in line for anything that flies.", president = "A. Fairweather",
            plan = ["air", "drone", "air", "rocket"], fallback = "bus"},
        {name = "Metro & Regional", about = "Buses, local trains and ferries.", president = "M. Penhale",
            plan = ["bus", "rail_pax", "bus", "ferry"], fallback = "bus"},
        {name = "Integrated Logistics", about = "Freight by road, rail and air.", president = "I. Marchetti",
            plan = ["truck", "rail_freight", "truck", "air"], fallback = "bus"},
    ];
    static LABELS = {bus = "Bus", truck = "Lorry", rail_pax = "Railway", rail_freight = "Goods railway", air = "Airline", ferry = "Ferry",
        drone = "Drone", rocket = "Rocket", hyperloop = "Hyperloop"};
    static FUTURE = ["drone", "rocket", "hyperloop"];
    /** What a company must have in the bank before it opens a route of its own, in thousands before inflation. */
    static WAR_CHEST = {bus = 60, truck = 80, rail_pax = 200, rail_freight = 200, air = 250, ferry = 80, drone = 200, rocket = 1500, hyperloop = 800};
    static BUILDING_FUND = 1000000000; ///< Lent while building, and taken back straight afterwards.
    static CAPITAL_PER_HEAD = 125;     ///< Cash each rival starts with, per inhabitant of the world.
    static LARGEST_CAPITAL = 10000000;

    ready = false;  ///< Whether the head start has finished.
    rivals = null;  ///< {company, profile, name, routes, built, stations, own}
    used = null;    ///< Shared by all builders; see Builder.
    news = null;    ///< Technology already announced.
    farms = null;   ///< See ServerFarms.
    old_pause_level = 1;

    constructor() {
        this.rivals = [];
        this.used = {};
        this.news = {};
        this.farms = [];
    }

    function Save() {
        return {ready = this.ready, rivals = this.rivals, used = this.used, news = this.news, farms = this.farms, old_pause_level = this.old_pause_level};
    }

    function Load(version, data) {
        foreach (key in ["ready", "rivals", "used", "news", "farms", "old_pause_level"]) if (key in data) this[key] = data[key];
    }

    function Start() {
        if (!this.ready && this.rivals.len() == 0) {
            this.HeadStart();
        } else if (!this.ready) {
            /* Saved in the middle of the head start: play on with what was built. */
            GSLog.Warning("This game was saved while the rivals were still building; their networks stay as they are.");
            this.OpenForBusiness();
        }
        this.Run();
    }

    /* ---- Before play ---- */

    function HeadStart() {
        if (GSGame.IsMultiplayer()) {
            GSLog.Warning("The head start needs a single-player game, because it is built while the game is paused.");
            this.ready = true;
            return;
        }
        local wanted = min(GSController.GetSetting("rivals"), EstablishedRivals.PROFILES.len());
        /* Still inside world generation, so the places are ready when the first day starts. */
        if (GSGameSettings.GetValue("difficulty.max_no_competitors") < wanted) GSGameSettings.SetValue("difficulty.max_no_competitors", wanted);
        GSGameSettings.SetValue("difficulty.competitors_interval", 0);

        local companies = [];
        for (local wait = 0; wait < 100 && companies.len() < wanted; wait++) {
            this.Sleep(1);
            companies = this.Companies();
        }
        if (companies.len() == 0) {
            GSLog.Error("No rival company opened, so there is no head start.");
            this.ready = true;
            return;
        }

        this.old_pause_level = GSGameSettings.GetValue("construction.command_pause_level");
        GSGameSettings.SetValue("construction.command_pause_level", 3);
        GSGame.Pause();
        local page = GSStoryPage.New(GSCompany.COMPANY_INVALID, "Your rivals");
        local progress = GSStoryPage.NewElement(page, GSStoryPage.SPET_TEXT, 0, "Your rivals are building their networks. The game starts by itself when they are done.");
        GSStoryPage.Show(page);

        local population = 0;
        foreach (town, _ in GSTownList()) population += GSTown.GetPopulation(town);
        for (local i = 0; i < min(wanted, companies.len()); i++) this.rivals.append(this.Found(companies[i], i));

        /* Take turns, so the first company does not get all the best places. */
        local size = GSController.GetSetting("head_start");
        local rounds = size == 1 ? 1 : min(3, 1 + population / 30000) + (size == 3 ? 2 : 0);
        local slots = EstablishedRivals.PROFILES[0].plan.len();
        for (local round = 0; round < rounds; round++) {
            for (local slot = 0; slot < slots; slot++) {
                foreach (rival in this.rivals) {
                    local done = 100 * (round * slots + slot) / (rounds * slots);
                    GSStoryPage.UpdateElement(progress, 0, "Your rivals are building their networks (" + done + "%): " + rival.name
                        + ". The game starts by itself when they are done.");
                    this.Open(rival, EstablishedRivals.PROFILES[rival.profile].plan[slot]);
                }
            }
        }
        foreach (rival in this.rivals) {
            if (rival.routes.len() == 0) this.Open(rival, EstablishedRivals.PROFILES[rival.profile].fallback);
            if (rival.routes.len() == 0) this.Open(rival, "bus");
            this.SetCash(rival, EstablishedRivals.BUILDING_FUND);
            this.Headquarters(rival);
            this.SetCash(rival, min(EstablishedRivals.LARGEST_CAPITAL, population * EstablishedRivals.CAPITAL_PER_HEAD));
        }
        this.Introduce(page, progress);
        this.OpenForBusiness();
        GSLog.Info("The rivals are ready after " + GSController.GetTick() + " steps.");
    }

    function OpenForBusiness() {
        this.ready = true;
        GSGameSettings.SetValue("construction.command_pause_level", this.old_pause_level);
        GSGame.Unpause();
    }

    /** Companies other than the player's, which is always the first in single-player. */
    function Companies() {
        local list = [];
        for (local i = 1; i < 15; i++) if (GSCompany.ResolveCompanyID(i) != GSCompany.COMPANY_INVALID) list.append(i);
        return list;
    }

    function Found(id, profile) {
        local company = GSCompanyMode(id);
        local character = EstablishedRivals.PROFILES[profile];
        GSCompany.SetName(character.name);
        GSCompany.SetPresidentName(character.president);
        GSCompany.SetAutoRenewStatus(true);
        GSCompany.SetAutoRenewMonths(0);
        GSCompany.SetAutoRenewMoney(0);
        return {company = id, profile = profile, name = GSCompany.GetName(id), routes = [], built = {}, stations = 0, own = true};
    }

    function Introduce(page, element) {
        GSStoryPage.UpdateElement(element, 0, "You are the newcomer. These companies were here first.");
        foreach (rival in this.rivals) {
            GSStoryPage.NewElement(page, GSStoryPage.SPET_TEXT, 0, rival.name + ": " + EstablishedRivals.PROFILES[rival.profile].about
                + (rival.routes.len() == 0 ? " Found nowhere to build yet." : ""));
            local home = GSCompany.GetCompanyHQ(rival.company);
            if (GSMap.IsValidTile(home)) GSStoryPage.NewElement(page, GSStoryPage.SPET_LOCATION, home, "Headquarters");
            foreach (route in rival.routes) {
                local count = route.vehicles.len();
                GSStoryPage.NewElement(page, GSStoryPage.SPET_LOCATION, route.a, EstablishedRivals.LABELS[route.kind] + ": " + route.name
                    + " (" + count + (count == 1 ? " vehicle)" : " vehicles)"));
            }
        }
        GSStoryPage.Show(page);
    }

    /* ---- Money ---- */

    function SetCash(rival, amount) {
        this.ClearLoan(rival);
        GSCompany.ChangeBankBalance(rival.company, amount - GSCompany.GetBankBalance(rival.company), GSCompany.EXPENSES_OTHER, GSMap.TILE_INVALID);
    }

    function ClearLoan(rival) {
        local company = GSCompanyMode(rival.company);
        GSCompany.SetLoanAmount(0);
    }

    /** Current price level relative to the start values, times 1000. */
    function PriceLevel() {
        local company = GSCompanyMode(this.rivals[0].company);
        return max(1000, GSCompany.GetMaxLoanAmount() / 300);
    }

    /* ---- Building ---- */

    /**
     * Open one route for a rival. The money is lent while building, so a half-built route never runs out of
     * cash. Before play the loan is written off; afterwards the company pays for everything it built.
     */
    function Open(rival, kind) {
        if (this.IsFuture(kind) && !GSController.GetSetting("future_tech")) return false;
        local before = GSCompany.GetBankBalance(rival.company);
        GSCompany.ChangeBankBalance(rival.company, EstablishedRivals.BUILDING_FUND, GSCompany.EXPENSES_OTHER, GSMap.TILE_INVALID);
        local async = GSAsyncMode(true);
        local route = Builder(rival.company, this.used).Build(kind);
        async = null;
        local cost = before + EstablishedRivals.BUILDING_FUND - GSCompany.GetBankBalance(rival.company);
        GSCompany.ChangeBankBalance(rival.company, -EstablishedRivals.BUILDING_FUND, GSCompany.EXPENSES_OTHER, GSMap.TILE_INVALID);
        rival.stations = this.CountStations(rival);
        if (route == null) {
            GSLog.Info(rival.name + ": no place for a new service (" + kind + ")");
            return false;
        }
        rival.routes.append(route);
        rival.built[kind] <- (kind in rival.built ? rival.built[kind] : 0) + 1;
        GSLog.Info(rival.name + ": " + EstablishedRivals.LABELS[kind] + " " + route.name + ", " + route.vehicles.len() + " vehicles, cost " + cost);
        return true;
    }

    function IsFuture(kind) {
        foreach (name in EstablishedRivals.FUTURE) if (name == kind) return true;
        return false;
    }

    function CountStations(rival) {
        local company = GSCompanyMode(rival.company);
        return GSStationList(GSStation.STATION_ANY).Count();
    }

    function Headquarters(rival) {
        if (rival.routes.len() == 0) return;
        local town = GSTile.GetClosestTown(rival.routes[0].a);
        local company = GSCompanyMode(rival.company);
        local list = Builder.Around(GSTown.GetLocation(town), 15);
        list.Valuate(GSTile.IsBuildableRectangle, 2, 2);
        list.KeepValue(1);
        list.Valuate(GSMap.DistanceManhattan, GSTown.GetLocation(town));
        list.Sort(GSList.SORT_BY_VALUE, true);
        foreach (tile, _ in list) if (GSCompany.BuildCompanyHQ(tile)) return;
    }

    /* ---- After the start ---- */

    function Run() {
        local farms = ServerFarms(this.farms);
        local month = GSDate.GetMonth(GSDate.GetCurrentDate());
        while (true) {
            this.HandleEvents(farms);
            farms.Daily();
            local now = GSDate.GetMonth(GSDate.GetCurrentDate());
            if (now != month) {
                month = now;
                farms.Monthly();
                foreach (rival in this.rivals) this.Monthly(rival);
            }
            this.Sleep(74);
        }
    }

    function HandleEvents(farms) {
        while (GSEventController.IsEventWaiting()) {
            local event = GSEventController.GetNextEvent();
            local gone = null, heir = null;
            if (event.GetEventType() == GSEvent.ET_COMPANY_BANKRUPT) gone = GSEventCompanyBankrupt.Convert(event).GetCompanyID();
            if (event.GetEventType() == GSEvent.ET_COMPANY_MERGER) {
                local merger = GSEventCompanyMerger.Convert(event);
                gone = merger.GetOldCompanyID();
                heir = merger.GetNewCompanyID();
            }
            if (gone == null) continue;
            farms.Inherit(gone, heir);
            foreach (index, rival in this.rivals) {
                if (rival.company != gone) continue;
                GSLog.Info(rival.name + " is gone.");
                this.rivals.remove(index);
                /* Otherwise the game would fill the empty place with a company that never builds. */
                local places = GSGameSettings.GetValue("difficulty.max_no_competitors");
                if (places > 0) GSGameSettings.SetValue("difficulty.max_no_competitors", places - 1);
                break;
            }
        }
    }

    function Monthly(rival) {
        local growth = GSController.GetSetting("growth");
        if (growth == 0 || !rival.own || GSCompany.ResolveCompanyID(rival.company) == GSCompany.COMPANY_INVALID) return;
        if (this.CountStations(rival) > rival.stations) {
            /* Somebody else is building for this company: an AI that plays for itself holds the place. */
            GSLog.Info(rival.name + " is run by its own AI, so this script leaves it alone from now on.");
            rival.own = false;
            return;
        }
        local months = GSDate.GetYear(GSDate.GetCurrentDate()) * 12 + GSDate.GetMonth(GSDate.GetCurrentDate()) + rival.profile;
        this.CareForFleet(rival, growth, months);
        if (months % [0, 12, 6, 3][growth] == 0) this.Expand(rival);
    }

    function CareForFleet(rival, growth, months) {
        local company = GSCompanyMode(rival.company);
        foreach (vehicle, _ in GSVehicleList()) {
            if (GSVehicle.IsStoppedInDepot(vehicle)) {
                GSVehicle.SellVehicle(vehicle);
            } else if (GSVehicle.GetAgeLeft(vehicle) < 365 && months % 3 == 0) {
                GSVehicle.SendVehicleToDepotForServicing(vehicle);
            }
        }
        for (local i = rival.routes.len() - 1; i >= 0; i--) {
            local route = rival.routes[i];
            this.CareForRoute(route, growth, months);
            if (route.vehicles.len() == 0) rival.routes.remove(i);
        }
        if (months % 12 == 0) this.Modernise();
    }

    /** Vehicles of a route now; renewing a vehicle gives it a new number, so follow the shared orders. */
    function VehiclesOf(route) {
        local found = [];
        foreach (vehicle in route.vehicles) {
            if (!GSVehicle.IsValidVehicle(vehicle)) continue;
            foreach (member, _ in GSVehicleList_SharedOrders(vehicle)) found.append(member);
            break;
        }
        if (found.len() == 0 && GSStation.IsValidStation(GSStation.GetStationID(route.a))) {
            foreach (vehicle, _ in GSVehicleList_Station(GSStation.GetStationID(route.a))) found.append(vehicle);
        }
        return found;
    }

    function CareForRoute(route, growth, months) {
        route.vehicles = this.VehiclesOf(route);
        if (route.vehicles.len() == 0) return;
        /* Railways have one train on one track. */
        local largest = route.kind.find("rail") != null || route.kind == "hyperloop" ? 1 : [0, 6, 12, 20][growth];
        local model = route.vehicles[0];
        local station = GSStation.GetStationID(route.a);
        local paying = GSVehicle.GetAge(model) < 365 || GSVehicle.GetProfitLastYear(model) > 0;
        if (route.vehicles.len() < largest && paying && GSStation.IsValidStation(station)
            && GSStation.GetCargoWaiting(station, route.cargo) > 2 * GSVehicle.GetCapacity(model, route.cargo)
            && GSCompany.GetBankBalance(GSCompany.COMPANY_SELF) > 3 * GSEngine.GetPrice(GSVehicle.GetEngineType(model))) {
            local copy = GSVehicle.CloneVehicle(route.depot, model, true);
            if (GSVehicle.IsValidVehicle(copy)) {
                GSVehicle.StartStopVehicle(copy);
                route.vehicles.append(copy);
            }
        }
        /* Sell one loss-maker a year. That also closes routes with nothing left to carry, such as those of a closed mine. */
        if (months % 12 != 6) return;
        foreach (vehicle in route.vehicles) {
            if (GSVehicle.GetAge(vehicle) < 730 || GSVehicle.GetProfitLastYear(vehicle) >= 0 || GSVehicle.GetProfitThisYear(vehicle) >= 0) continue;
            GSVehicle.SendVehicleToDepot(vehicle);
            break;
        }
    }

    /** Replace buses and lorries with clearly better ones as they come out. */
    function Modernise() {
        local seen = {};
        foreach (vehicle, _ in GSVehicleList()) {
            if (GSVehicle.GetVehicleType(vehicle) != GSVehicle.VT_ROAD) continue;
            local engine = GSVehicle.GetEngineType(vehicle);
            if (engine in seen) continue;
            seen[engine] <- true;
            local better = Builder.RoadEngine(GSEngine.GetCargoType(engine));
            if (better == null || better == engine) continue;
            if (GSEngine.GetMaxSpeed(better) * GSEngine.GetCapacity(better) < GSEngine.GetMaxSpeed(engine) * GSEngine.GetCapacity(engine) * 5 / 4) continue;
            GSGroup.SetAutoReplace(GSGroup.GROUP_ALL, engine, better);
        }
    }

    /** Open the affordable service this company has least of, new technology first. */
    function Expand(rival) {
        local plan = EstablishedRivals.PROFILES[rival.profile].plan;
        local level = this.PriceLevel();
        local balance = GSCompany.GetBankBalance(rival.company);
        local choices = [];
        foreach (index, kind in plan) {
            if (balance < EstablishedRivals.WAR_CHEST[kind] * level) continue;
            local rank = (kind in rival.built ? rival.built[kind] : 0) * 10 + index;
            choices.append({kind = kind, rank = this.IsFuture(kind) ? rank - 5 : rank});
        }
        choices.sort(function(a, b) { return a.rank - b.rank; });
        foreach (choice in choices) {
            if (!this.Open(rival, choice.kind)) continue;
            local route = rival.routes[rival.routes.len() - 1];
            if (this.IsFuture(choice.kind) && !(choice.kind in this.news)) {
                this.news[choice.kind] <- true;
                GSNews.Create(GSNews.NT_GENERAL, rival.name + " opens the first " + EstablishedRivals.LABELS[choice.kind].tolower() + " service: " + route.name,
                    GSCompany.COMPANY_INVALID, GSNews.NR_TILE, route.a);
            }
            return;
        }
    }
}
