/* GPL-2.0-only. OpenTTD only lets AIs open rival companies; the game script does all the work. */
class RivalSeat extends AIController {
    function Start() {
        while (true) {
            while (AIEventController.IsEventWaiting()) AIEventController.GetNextEvent();
            this.Sleep(740);
        }
    }
    function Save() { return {}; }
    function Load(version, data) {}
}
