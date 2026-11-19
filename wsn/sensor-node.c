#include "contiki.h"
#include "sys/node-id.h"
#include "sys/log.h"
#include "net/routing/routing.h"
#include "net/netstack.h"
#include "net/ipv6/simple-udp.h"
#include "random.h"

#include <stdio.h>
#include <string.h>
#include <stdlib.h>

#define LOG_MODULE "WSN-App"
#define LOG_LEVEL LOG_LEVEL_INFO

#define UDP_PORT 5678
#define ROOT_NODE_ID 1
#define SEND_INTERVAL (5 * CLOCK_SECOND)

static struct simple_udp_connection udp_conn;

PROCESS(sensor_node_process, "Industrial WSN Sensor Node");
AUTOSTART_PROCESSES(&sensor_node_process);

/*---------------------------------------------------------------------------*/
/* Receiver Callback (Executed only on Root/Sink Node)                       */
/*---------------------------------------------------------------------------*/
static void
rx_callback(struct simple_udp_connection *c,
            const uip_ipaddr_t *sender_addr,
            uint16_t sender_port,
            const uip_ipaddr_t *receiver_addr,
            uint16_t receiver_port,
            const uint8_t *data,
            uint16_t datalen)
{
  char rx_buf[128];
  uint16_t len = datalen < sizeof(rx_buf) - 1 ? datalen : sizeof(rx_buf) - 1;
  memcpy(rx_buf, data, len);
  rx_buf[len] = '\0';

  /* Parse message: node_id|seq|temp_x100|vib_x100|bat|event */
  unsigned int src_id = 0, seq = 0, bat = 100;
  int temp_x100 = 0, vib_x100 = 0;
  char event_str[32] = "UNKNOWN";

  int fields = sscanf(rx_buf, "%u|%u|%d|%d|%u|%31s",
                      &src_id, &seq, &temp_x100, &vib_x100, &bat, event_str);

  if(fields == 6) {
    /* Print machine-readable JSON line with [FOG_INPUT] prefix for the Fog Node */
    printf("[FOG_INPUT] {\"node\":%u,\"seq\":%u,\"temp\":%d.%02d,\"vib\":%d.%02d,\"bat\":%u,\"event\":\"%s\"}\n",
           src_id, seq,
           temp_x100 / 100, abs(temp_x100 % 100),
           vib_x100 / 100, abs(vib_x100 % 100),
           bat, event_str);
  } else {
    /* Raw logging if format differed */
    printf("[FOG_RAW] %s\n", rx_buf);
  }
}

/*---------------------------------------------------------------------------*/
/* Main Process Thread                                                       */
/*---------------------------------------------------------------------------*/
PROCESS_THREAD(sensor_node_process, ev, data)
{
  static struct etimer periodic_timer;
  static uint16_t seq_num = 0;
  static uint8_t battery = 100;
  char tx_buf[128];
  uip_ipaddr_t root_ip;

  PROCESS_BEGIN();

  /* Initialize UDP connection */
  simple_udp_register(&udp_conn, UDP_PORT, NULL, UDP_PORT, rx_callback);

  if(node_id == ROOT_NODE_ID) {
    /* Node 1 becomes the RPL DODAG Root / Border Gateway */
    NETSTACK_ROUTING.root_start();
    LOG_INFO("Node %u configured as RPL DODAG Root (Fog Gateway)\n", node_id);
  } else {
    LOG_INFO("Node %u started as Sensor Client. Waiting for RPL DAG...\n", node_id);
  }

  /* Set periodic transmission timer with slight random jitter to prevent collisions */
  etimer_set(&periodic_timer, SEND_INTERVAL + (random_rand() % (2 * CLOCK_SECOND)));

  while(1) {
    PROCESS_WAIT_EVENT_UNTIL(etimer_expired(&periodic_timer));

    /* Only sender nodes transmit telemetry */
    if(node_id != ROOT_NODE_ID) {
      if(NETSTACK_ROUTING.node_is_reachable() && NETSTACK_ROUTING.get_root_ipaddr(&root_ip)) {
        seq_num++;

        /* Simulate realistic industrial sensor dynamics */
        int temp_x100;
        int vib_x100;
        const char *event_type = "NORMAL";

        /* Randomly inject events to test Semantic Value of Information (VoI) */
        unsigned int dice = random_rand() % 100;

        if(dice < 10) {
          /* Severe Overheat Event (High Semantic Value) */
          temp_x100 = 8500 + (random_rand() % 1200); /* 85.0C - 97.0C */
          vib_x100 = 150 + (random_rand() % 100);    /* 1.5g - 2.5g */
          event_type = "CRITICAL_OVERHEAT";
        } else if(dice < 20) {
          /* High Vibration / Bearing Anomaly (High Semantic Value) */
          temp_x100 = 3500 + (random_rand() % 500);  /* 35.0C - 40.0C */
          vib_x100 = 550 + (random_rand() % 350);    /* 5.5g - 9.0g */
          event_type = "VIBRATION_WARNING";
        } else {
          /* Normal Routine Operation (Low Semantic Value) */
          temp_x100 = 2200 + (random_rand() % 400);  /* 22.0C - 26.0C */
          vib_x100 = 20 + (random_rand() % 30);      /* 0.2g - 0.5g */
          event_type = "NORMAL";
        }

        /* Simulate battery consumption */
        if(seq_num % 20 == 0 && battery > 10) {
          battery--;
        }

        /* Format payload: node_id|seq|temp_x100|vib_x100|bat|event */
        snprintf(tx_buf, sizeof(tx_buf), "%u|%u|%d|%d|%u|%s",
                 node_id, seq_num, temp_x100, vib_x100, battery, event_type);

        LOG_INFO("TX [Seq %u] (%s): Temp=%d.%02d C, Vib=%d.%02d g, Bat=%u%%\n",
                 seq_num, event_type,
                 temp_x100 / 100, abs(temp_x100 % 100),
                 vib_x100 / 100, abs(vib_x100 % 100),
                 battery);

        simple_udp_sendto(&udp_conn, tx_buf, strlen(tx_buf), &root_ip);
      } else {
        LOG_INFO("Node %u searching for RPL parent/root...\n", node_id);
      }
    }

    /* Reset timer with jitter */
    etimer_set(&periodic_timer, SEND_INTERVAL + (random_rand() % (2 * CLOCK_SECOND)));
  }

  PROCESS_END();
}
