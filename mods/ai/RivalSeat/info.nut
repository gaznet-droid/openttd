/* GPL-2.0-only. Rival Seat: holds a company's place for the Established Rivals game script. */
class RivalSeatInfo extends AIInfo {
    function GetAuthor() { return "Future Logistics contributors"; }
    function GetName() { return "RivalSeat"; }
    function GetDescription() { return "Does nothing by itself. It holds a company's place so that the Established Rivals game script can run it."; }
    function GetVersion() { return 1; }
    function GetDate() { return "2026-12-23"; }
    function GetShortName() { return "RVST"; }
    function GetAPIVersion() { return "15"; }
    function CreateInstance() { return "RivalSeat"; }
}
RegisterAI(RivalSeatInfo());
