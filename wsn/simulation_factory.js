/* Cooja Headless Test Script for 1000m2 Factory MRM Simulation (150s simulated time) */
TIMEOUT(155000, log.testOK());

while (true) {
  log.log(time + "|" + id + "|" + msg + "\n");
  YIELD();
  if (time >= 150000000) {
    log.testOK();
  }
}
