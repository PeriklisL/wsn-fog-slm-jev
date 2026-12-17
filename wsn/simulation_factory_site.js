/* Cooja Headless Test Script for 350x160m (56,000 m2) 80-Node Expanded Factory + Outdoor EV/IoT Site (210s) */
TIMEOUT(215000, log.testOK());

while (true) {
  log.log(time + "|" + id + "|" + msg + "\n");
  YIELD();
  if (time >= 210000000) {
    log.testOK();
  }
}
