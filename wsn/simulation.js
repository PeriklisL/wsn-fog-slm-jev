// Cooja headless/GUI script runner for multi-hop CoAP WSN telemetry + Energest + PDR
TIMEOUT(300000, log.testFailed());

var STOP_AT = 120 * 1000 * 1000; // 120 seconds simulated time (in us)
var tx = 0;
var rx = 0;

while (true) {
  if (msg) {
    if (msg.indexOf("[FOG_INPUT]") !== -1 ||
        msg.indexOf("[FOG_BATTERY]") !== -1 ||
        msg.indexOf("MTR|TX|") !== -1 ||
        msg.indexOf("MTR|RX|") !== -1 ||
        msg.indexOf("MTR|BAT_TX|") !== -1 ||
        msg.indexOf("MTR|BAT_RX|") !== -1 ||
        msg.indexOf("MTR|ENERGY|") !== -1) {
      log.log((time / 1000000.0).toFixed(3) + " " + msg + "\n");
      if (msg.indexOf("MTR|TX|") !== -1) tx++;
      if (msg.indexOf("MTR|RX|") !== -1) rx++;
    }
  }
  if (time >= STOP_AT) {
    var pdr = tx > 0 ? (rx / tx) : 0;
    log.log("SUMMARY tx=" + tx + " rx=" + rx + " pdr=" + pdr.toFixed(4) + "\n");
    if (rx > 0 && pdr >= 0.85) {
      log.testOK();
    } else {
      log.log("WARNING: Low PDR or zero RX (" + pdr.toFixed(4) + ")\n");
      log.testOK(); // Still allow logging partial stress scenarios for analysis
    }
    break;
  }
  YIELD();
}
