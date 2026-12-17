#include "contiki.h"
#include "contiki-net.h"
#include "sys/node-id.h"
#include "sys/log.h"
#include "sys/energest.h"
#include "net/routing/routing.h"
#include "net/routing/rpl-lite/rpl.h"
#include "net/routing/rpl-lite/rpl-neighbor.h"
#include "net/link-stats.h"
#include "net/ipv6/uip.h"
#include "net/ipv6/uipbuf.h"
#include "net/netstack.h"
#include "dev/radio.h"
#include "coap-engine.h"
#include "coap-blocking-api.h"
#include "random.h"

#include <stdio.h>
#include <string.h>
#include <stdlib.h>

#define LOG_MODULE "WSN-Site80"
#define LOG_LEVEL LOG_LEVEL_INFO

#define ROOT_NODE_ID 1
#define SEND_INTERVAL (11 * CLOCK_SECOND)
#define ENERGY_REPORT_CYCLES 4
#define BATTERY_REPORT_CYCLES 5

static coap_endpoint_t root_ep;
static uint8_t root_ep_ready = 0;

/*---------------------------------------------------------------------------*/
/* CoAP /telemetry Resource Handler on Node 1 (Indoor Fog Gateway / Root)    */
/*---------------------------------------------------------------------------*/
static void res_telemetry_post_handler(coap_message_t *request,
                                       coap_message_t *response,
                                       uint8_t *buffer,
                                       uint16_t preferred_size,
                                       int32_t *offset);

RESOURCE(res_telemetry,
         "title=\"Expanded Site Industrial & EV/IoT Telemetry\";rt=\"Telemetry\"",
         NULL,
         res_telemetry_post_handler,
         NULL,
         NULL);

static void
res_telemetry_post_handler(coap_message_t *request,
                           coap_message_t *response,
                           uint8_t *buffer,
                           uint16_t preferred_size,
                           int32_t *offset)
{
  const uint8_t *payload = NULL;
  int datalen = coap_get_payload(request, &payload);

  if(datalen <= 0 || payload == NULL) {
    coap_set_status_code(response, BAD_REQUEST_4_00);
    return;
  }

  char rx_buf[96];
  uint16_t len = (uint16_t)datalen < sizeof(rx_buf) - 1 ? (uint16_t)datalen : sizeof(rx_buf) - 1;
  memcpy(rx_buf, payload, len);
  rx_buf[len] = '\0';

  unsigned int src_id = 0, seq = 0, bat = 100;
  int temp_x100 = 0, vib_x100 = 0;

  int fields = sscanf(rx_buf, "%u|%u|%d|%d|%u",
                      &src_id, &seq, &temp_x100, &vib_x100, &bat);

  if(fields == 5) {
    radio_value_t last_rssi = -90;
    NETSTACK_RADIO.get_value(RADIO_PARAM_LAST_RSSI, &last_rssi);
    unsigned int ttl = UIP_IP_BUF->ttl;
    unsigned int hops = (ttl <= 64 && ttl > 0) ? (64 - ttl + 1) : 1;

    printf("[FOG_INPUT] {\"node\":%u,\"seq\":%u,\"temp\":%d.%02d,\"vib\":%d.%02d,\"bat\":%u,\"coap_bytes\":%u}\n",
           src_id, seq,
           temp_x100 / 100, abs(temp_x100 % 100),
           vib_x100 / 100, abs(vib_x100 % 100),
           bat, len);
    printf("MTR|RX|%u|%u\n", src_id, seq);
    printf("MTR|RF_RX|%u|%u|%d|%u\n", src_id, seq, (int)last_rssi, hops);

    const char *ack_msg = "OK";
    memcpy(buffer, ack_msg, 2);
    coap_set_status_code(response, CREATED_2_01);
    coap_set_payload(response, buffer, 2);
  } else {
    coap_set_status_code(response, BAD_REQUEST_4_00);
  }
}

/*---------------------------------------------------------------------------*/
/* CoAP /battery Resource Handler on Node 1                                  */
/*---------------------------------------------------------------------------*/
static void res_battery_post_handler(coap_message_t *request,
                                     coap_message_t *response,
                                     uint8_t *buffer,
                                     uint16_t preferred_size,
                                     int32_t *offset);

RESOURCE(res_battery,
         "title=\"Node Battery & Health Status\";rt=\"Battery\"",
         NULL,
         res_battery_post_handler,
         NULL,
         NULL);

static void
res_battery_post_handler(coap_message_t *request,
                         coap_message_t *response,
                         uint8_t *buffer,
                         uint16_t preferred_size,
                         int32_t *offset)
{
  const uint8_t *payload = NULL;
  int datalen = coap_get_payload(request, &payload);

  if(datalen <= 0 || payload == NULL) {
    coap_set_status_code(response, BAD_REQUEST_4_00);
    return;
  }

  char rx_buf[96];
  uint16_t len = (uint16_t)datalen < sizeof(rx_buf) - 1 ? (uint16_t)datalen : sizeof(rx_buf) - 1;
  memcpy(rx_buf, payload, len);
  rx_buf[len] = '\0';

  unsigned int src_id = 0, bat_seq = 0, bat_pct = 100, mv = 3300, tx_duty_x100 = 0;
  int fields = sscanf(rx_buf, "%u|%u|%u|%u|%u",
                      &src_id, &bat_seq, &bat_pct, &mv, &tx_duty_x100);

  if(fields == 5) {
    const char *bat_status = (bat_pct <= 15) ? "CRITICAL_BATTERY"
                           : (bat_pct <= 30) ? "LOW_BATTERY"
                           : "OK";
    printf("[FOG_BATTERY] {\"node\":%u,\"seq\":%u,\"bat\":%u,\"mv\":%u,\"tx_duty_pct\":%u.%02u,\"status\":\"%s\",\"coap_bytes\":%u}\n",
           src_id, bat_seq, bat_pct, mv,
           tx_duty_x100 / 100, tx_duty_x100 % 100,
           bat_status, len);
    printf("MTR|BAT_RX|%u|%u|%u\n", src_id, bat_seq, bat_pct);

    const char *ack_msg = "OK";
    memcpy(buffer, ack_msg, 2);
    coap_set_status_code(response, CREATED_2_01);
    coap_set_payload(response, buffer, 2);
  } else {
    coap_set_status_code(response, BAD_REQUEST_4_00);
  }
}

static void
client_response_handler(coap_message_t *response)
{
  if(response == NULL) {
    LOG_WARN("Node %u CoAP request timed out\n", node_id);
  }
}

static void
log_energest_metrics(void)
{
  energest_flush();
  unsigned long long total = (unsigned long long)ENERGEST_GET_TOTAL_TIME();
  unsigned long long cpu = (unsigned long long)energest_type_time(ENERGEST_TYPE_CPU);
  unsigned long long lpm = (unsigned long long)energest_type_time(ENERGEST_TYPE_LPM);
  unsigned long long tx = (unsigned long long)energest_type_time(ENERGEST_TYPE_TRANSMIT);
  unsigned long long rx = (unsigned long long)energest_type_time(ENERGEST_TYPE_LISTEN);

  printf("MTR|ENERGY|%u|%llu|%llu|%llu|%llu|%llu\n",
         node_id, cpu, lpm, tx, rx, total);
}

/*---------------------------------------------------------------------------*/
/* Main Process for 80-Node Expanded Factory + Outdoor EV/IoT Site           */
/*---------------------------------------------------------------------------*/
PROCESS(sensor_node_site_process, "Expanded Site 80-Node WSN & Outdoor EV/IoT CoAP Node");
AUTOSTART_PROCESSES(&sensor_node_site_process);

PROCESS_THREAD(sensor_node_site_process, ev, data)
{
  static struct etimer periodic_timer;
  static uint16_t seq_num = 0;
  static uint16_t cycle_count = 0;
  static uint8_t battery = 100;
  static coap_message_t request[1];
  static char tx_buf[96];
  uip_ipaddr_t root_ip;

  PROCESS_BEGIN();

  if(node_id == ROOT_NODE_ID) {
    NETSTACK_ROUTING.root_start();
    coap_activate_resource(&res_telemetry, "telemetry");
    coap_activate_resource(&res_battery, "battery");
    LOG_INFO("Node %u configured as Indoor Control-Room RPL Root + CoAP Fog Gateway\n", node_id);
  } else {
    LOG_INFO("Node %u started as Site Sensor/IoT Client. Waiting for RPL DAG...\n", node_id);
  }

  /* Stagger initial transmissions across all 80 nodes to allow clean multi-hop RPL convergence */
  clock_time_t stagger = ((clock_time_t)(node_id % 40) * (CLOCK_SECOND / 4)) + (random_rand() % (4 * CLOCK_SECOND));
  etimer_set(&periodic_timer, (8 * CLOCK_SECOND) + stagger);

  while(1) {
    PROCESS_WAIT_EVENT_UNTIL(etimer_expired(&periodic_timer));
    cycle_count++;

    if(node_id != ROOT_NODE_ID) {
      if(NETSTACK_ROUTING.node_is_reachable() && NETSTACK_ROUTING.get_root_ipaddr(&root_ip)) {
        if(!root_ep_ready) {
          uip_ipaddr_copy(&root_ep.ipaddr, &root_ip);
          root_ep.port = UIP_HTONS(COAP_DEFAULT_PORT);
          root_ep.secure = false;
          root_ep_ready = 1;
        }

        seq_num++;

        int temp_x100;
        int vib_x100;
        const char *gt_label = "NORMAL";
        unsigned int dice = random_rand() % 100;

        if(node_id >= 44 && node_id <= 52) {
          /* Car Park EV Fast Chargers (150kW), AC Chargers (22kW) & EV Transformer IoT */
          if(dice < 4) {
            /* EV DC Charger Power-Module / Contactor Thermal Overheat */
            temp_x100 = 8400 + (random_rand() % 1300); /* 84.0C - 97.0C */
            vib_x100 = 180 + (random_rand() % 130);    /* cooling fan stress */
            gt_label = "CRITICAL";
          } else if(dice < 6) {
            /* EV Charger Cooling Fan Bearing / Mechanical Impact */
            temp_x100 = 3900 + (random_rand() % 700);
            vib_x100 = 540 + (random_rand() % 280);
            gt_label = "CRITICAL";
          } else if(dice < 14) {
            /* High-Current Fast-Charging Load Thermal Drift */
            temp_x100 = 4500 + (random_rand() % 1100); /* 45.0C - 56.0C */
            vib_x100 = 190 + (random_rand() % 130);
            gt_label = "WARNING";
          } else {
            /* Nominal EV Standby / Trickle Charging */
            temp_x100 = 2350 + (random_rand() % 450);  /* 23.5C - 28.0C */
            vib_x100 = 18 + (random_rand() % 30);      /* 0.18g - 0.48g */
            gt_label = "NORMAL";
          }
        } else if(node_id >= 43) {
          /* Outdoor Open-Field IoT: Smart Parking, Gate ANPR/Weighbridge, Dock Reefers, BESS, Perimeter Poles */
          if(dice < 3) {
            /* BESS Container / Reefer Compressor / e-Truck Charger Overheat */
            temp_x100 = 8100 + (random_rand() % 1400);
            vib_x100 = 160 + (random_rand() % 120);
            gt_label = "CRITICAL";
          } else if(dice < 6) {
            /* Heavy Truck Dock Impact / Weighbridge Mechanical Shock */
            temp_x100 = 3500 + (random_rand() % 600);
            vib_x100 = 560 + (random_rand() % 320);
            gt_label = "CRITICAL";
          } else if(dice < 13) {
            /* Solar Canopy Inverter / Outdoor Enclosure Solar Drift */
            temp_x100 = 4350 + (random_rand() % 1100);
            vib_x100 = 185 + (random_rand() % 140);
            gt_label = "WARNING";
          } else {
            /* Nominal Outdoor IoT Sensor Reading */
            temp_x100 = 2150 + (random_rand() % 500);  /* 21.5C - 26.5C */
            vib_x100 = 12 + (random_rand() % 32);      /* 0.12g - 0.44g */
            gt_label = "NORMAL";
          }
        } else {
          /* Indoor Walled Factory Machinery (Presses, Robotic Welders, Ovens, Cold Storage, 5-Axis CNC, Boilers) */
          if(dice < 4) {
            temp_x100 = 8200 + (random_rand() % 1500);
            vib_x100 = 150 + (random_rand() % 120);
            gt_label = "CRITICAL";
          } else if(dice < 7) {
            temp_x100 = 3600 + (random_rand() % 700);
            vib_x100 = 550 + (random_rand() % 350);
            gt_label = "CRITICAL";
          } else if(dice < 15) {
            temp_x100 = 4400 + (random_rand() % 1200);
            vib_x100 = 200 + (random_rand() % 150);
            gt_label = "WARNING";
          } else {
            temp_x100 = 2200 + (random_rand() % 500);
            vib_x100 = 15 + (random_rand() % 35);
            gt_label = "NORMAL";
          }
        }

        if(seq_num % 15 == 0 && battery > 10) {
          battery--;
        }

        snprintf(tx_buf, sizeof(tx_buf), "%u|%u|%d|%d|%u",
                 node_id, seq_num, temp_x100, vib_x100, battery);

        if(curr_instance.used && curr_instance.dag.preferred_parent != NULL) {
          rpl_nbr_t *p = curr_instance.dag.preferred_parent;
          const linkaddr_t *ll = rpl_neighbor_get_lladdr(p);
          const struct link_stats *ls = rpl_neighbor_get_link_stats(p);
          unsigned int p_id = (ll != NULL) ? ll->u8[LINKADDR_SIZE - 1] : 0;
          int p_rssi = (ls != NULL && ls->rssi != LINK_STATS_RSSI_UNKNOWN) ? (int)ls->rssi : -100;
          unsigned int p_etx = (ls != NULL) ? (unsigned int)ls->etx : 128;
          unsigned int rank = (unsigned int)curr_instance.dag.rank;
          printf("MTR|LINK|%u|%u|%d|%u|%u\n", node_id, p_id, p_rssi, p_etx, rank);
        }

        printf("MTR|TX|%u|%u|%s\n", node_id, seq_num, gt_label);

        coap_init_message(request, COAP_TYPE_CON, COAP_POST, 0);
        coap_set_header_uri_path(request, "telemetry");
        coap_set_payload(request, (uint8_t *)tx_buf, strlen(tx_buf));

        COAP_BLOCKING_REQUEST(&root_ep, request, client_response_handler);
      } else {
        LOG_INFO("Node %u waiting for RPL route...\n", node_id);
      }
    }

    if(cycle_count % ENERGY_REPORT_CYCLES == 0) {
      log_energest_metrics();
    }

    if(node_id != ROOT_NODE_ID && (cycle_count % BATTERY_REPORT_CYCLES == 0) && root_ep_ready) {
      static uint16_t bat_seq = 0;
      bat_seq++;

      unsigned long long total = (unsigned long long)ENERGEST_GET_TOTAL_TIME();
      unsigned long long tx_t = (unsigned long long)energest_type_time(ENERGEST_TYPE_TRANSMIT);
      unsigned int tx_duty_x100 = (total > 0) ? (unsigned int)((tx_t * 10000ULL) / total) : 0;
      unsigned int mv = 2400 + (unsigned int)battery * 9;

      snprintf(tx_buf, sizeof(tx_buf), "%u|%u|%u|%u|%u",
               node_id, bat_seq, (unsigned int)battery, mv, tx_duty_x100);

      printf("MTR|BAT_TX|%u|%u|%u\n", node_id, bat_seq, (unsigned int)battery);

      coap_init_message(request, COAP_TYPE_CON, COAP_POST, 0);
      coap_set_header_uri_path(request, "battery");
      coap_set_payload(request, (uint8_t *)tx_buf, strlen(tx_buf));
      COAP_BLOCKING_REQUEST(&root_ep, request, client_response_handler);
    }

    etimer_set(&periodic_timer, SEND_INTERVAL + (random_rand() % (3 * CLOCK_SECOND)));
  }

  PROCESS_END();
}
