/*
 * GPL-2.0-only. Server farms: whoever delivers to one, the company that founded it earns the money.
 *
 * The server farm is an industry of the Future Logistics NewGRF (data_centre in its source). Scripts cannot see
 * who founded an industry, so the NewGRF puts it in the production level: 100 plus the company number.
 * The deliverer still gets the game's normal payment; this is money on top of it.
 */
class ServerFarms {
    static GRF = 0x464C0101;  ///< "FL\01\01"
    static LOCAL_ID = 0;      ///< Of the industry in that NewGRF.
    static FOUNDER_BASE = 100;
    /** Earnings for each unit, as a multiple of what the game pays to carry it over DISTANCE tiles in DAYS days. */
    static RATES = {GOOD = 10, VALU = 50, GOLD = 50, DIAM = 50};
    static DISTANCE = 100;
    static DAYS = 10;
    /** The game has no income line for industries. Ships earn least for most companies, so it stands out there. */
    static ACCOUNT = GSCompany.EXPENSES_SHIP_INC;

    farms = null;  ///< {id, built, owner, due, last, total}; owner is null once nobody is left to pay.
    cargos = null; ///< Cargo to rate.

    constructor(saved) {
        this.farms = saved;
        this.cargos = {};
        foreach (cargo, _ in GSCargoList()) {
            local label = GSCargo.GetCargoLabel(cargo);
            if (label in ServerFarms.RATES) this.cargos[cargo] <- ServerFarms.RATES[label];
        }
    }

    /** Notice new farms and closed ones, and count what was delivered. Called about once a day. */
    function Daily() {
        local type = GSIndustryType.ResolveNewGRFID(ServerFarms.GRF, ServerFarms.LOCAL_ID);
        if (!GSIndustryType.IsValidIndustryType(type)) return;
        local present = GSIndustryList();
        present.Valuate(GSIndustry.GetIndustryType);
        present.KeepValue(type);
        for (local i = this.farms.len() - 1; i >= 0; i--) {
            local farm = this.farms[i];
            if (present.HasItem(farm.id) && GSIndustry.GetConstructionDate(farm.id) == farm.built) {
                present.RemoveItem(farm.id);
                this.Count(farm);
            } else {
                this.Pay(farm);
                this.farms.remove(i);
            }
        }
        foreach (id, _ in present) {
            local owner = GSIndustry.GetProductionLevel(id) - ServerFarms.FOUNDER_BASE;
            if (owner < 0 || GSCompany.ResolveCompanyID(owner) == GSCompany.COMPANY_INVALID) owner = null;
            local farm = {id = id, built = GSIndustry.GetConstructionDate(id), owner = owner, due = 0, last = 0, total = 0};
            this.farms.append(farm);
            this.Count(farm); // The game counts deliveries only after the first time it is asked.
            this.Describe(farm);
            GSLog.Info(GSIndustry.GetName(id) + " founded by " + (owner == null ? "nobody" : GSCompany.GetName(owner)));
        }
    }

    function Count(farm) {
        foreach (cargo, rate in this.cargos) {
            local units = 0;
            for (local company = 0; company < 15; company++) {
                units += max(0, GSCargoMonitor.GetIndustryDeliveryAmount(company, cargo, farm.id, true));
            }
            if (units > 0) farm.due += units * rate * GSCargo.GetCargoIncome(cargo, ServerFarms.DISTANCE, ServerFarms.DAYS);
        }
    }

    function Monthly() {
        foreach (farm in this.farms) {
            farm.last = this.Pay(farm);
            this.Describe(farm);
        }
    }

    function Pay(farm) {
        local amount = farm.due * [50, 100, 200][GSController.GetSetting("server_farms") - 1] / 100;
        farm.due = 0;
        if (amount <= 0 || farm.owner == null) return 0;
        local tile = GSIndustry.IsValidIndustry(farm.id) ? GSIndustry.GetLocation(farm.id) : GSMap.TILE_INVALID;
        if (!GSCompany.ChangeBankBalance(farm.owner, amount, ServerFarms.ACCOUNT, tile)) return 0;
        farm.total += amount;
        return amount;
    }

    /** Shown in the window of the industry. */
    function Describe(farm) {
        if (farm.owner == null) {
            GSIndustry.SetText(farm.id, GSText(GSText.STR_FARM_NOBODY));
        } else {
            GSIndustry.SetText(farm.id, GSText(GSText.STR_FARM_EARNINGS, farm.owner, farm.last, farm.total));
        }
    }

    /** A company is gone: its farms go to the company that bought it, or to nobody. */
    function Inherit(old_company, new_company) {
        foreach (farm in this.farms) {
            if (farm.owner != old_company) continue;
            farm.owner = new_company;
            this.Describe(farm);
        }
    }
}
