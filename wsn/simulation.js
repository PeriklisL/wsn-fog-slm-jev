// Cooja script runner for telemetry extraction
TIMEOUT(60000, log.log("Simulation finished timeout.\n"));

var count = 0;
while (true) {
  if (msg) {
    if (msg.indexOf("[FOG_INPUT]") !== -1) {
      log.log(msg + "\n");
      count++;
      if (count >= 15) {
        log.log("Captured 15 telemetry messages! TEST OK\n");
        log.testOK();
        break;
      }
    }
  }
  YIELD();
}
