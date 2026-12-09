/* Cooja Headless Test Script for 200x50m (10,000 m2) 28-Node Factory MRM Simulation (180s) */
TIMEOUT(185000, log.testOK());

while (true) {
  log.log(time + "|" + id + "|" + msg + "\n");
  YIELD();
  if (time >= 180000000) {
    log.testOK();
  }
}
