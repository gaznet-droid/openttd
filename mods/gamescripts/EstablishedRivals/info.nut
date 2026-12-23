/* GPL-2.0-only. Established Rivals: rival companies with working networks before play starts. */
class EstablishedRivalsInfo extends GSInfo {
    function GetAuthor() { return "Future Logistics contributors"; }
    function GetName() { return "EstablishedRivals"; }
    function GetDescription() { return "You are the newcomer: up to four rival companies already run railways, airlines, buses, lorries and ferries when the game starts, and keep growing. Also pays the founders of server farms. Install the small RivalSeat AI with it."; }
    function GetVersion() { return 2; }
    function GetDate() { return "2026-12-23"; }
    function GetShortName() { return "ESRV"; }
    function GetAPIVersion() { return "15"; }
    function MinVersionToLoad() { return 1; }
    function CreateInstance() { return "EstablishedRivals"; }

    function GetSettings() {
        AddSetting({name = "rivals", description = "Number of established rivals", min_value = 1, max_value = 4, default_value = 4, flags = CONFIG_NONE});
        AddSetting({name = "head_start", description = "Size of their head start", min_value = 1, max_value = 3, default_value = 2, flags = CONFIG_NONE});
        AddLabels("head_start", {_1 = "Small", _2 = "Normal", _3 = "Large"});
        AddSetting({name = "growth", description = "How fast they grow afterwards", min_value = 0, max_value = 3, default_value = 2, flags = CONFIG_INGAME});
        AddLabels("growth", {_0 = "Leave them to their own AI", _1 = "Slowly", _2 = "Normally", _3 = "Quickly"});
        AddSetting({name = "future_tech", description = "Rivals use drones, rockets and hyperloop (needs the Future Logistics NewGRFs)", min_value = 0, max_value = 1, default_value = 1, flags = CONFIG_BOOLEAN | CONFIG_INGAME});
        AddSetting({name = "server_farms", description = "What server farms earn for their founder (needs the Future Logistics NewGRF)", min_value = 1, max_value = 3, default_value = 2, flags = CONFIG_INGAME});
        AddLabels("server_farms", {_1 = "Half", _2 = "Normal", _3 = "Double"});
    }
}
RegisterGS(EstablishedRivalsInfo());
