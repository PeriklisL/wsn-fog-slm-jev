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

/* Ρυθμίσεις καταγραφής και βασικές σταθερές του κόμβου */
#define LOG_MODULE "WSN-CoAP"
#define LOG_LEVEL LOG_LEVEL_INFO

#define ROOT_NODE_ID 1
#define SEND_INTERVAL (5 * CLOCK_SECOND)
#define ENERGY_REPORT_CYCLES 6 /* Report Energest every ~30s */
#define BATTERY_REPORT_CYCLES 6 /* Send CoAP /battery status every ~30-35s */

static coap_endpoint_t root_ep;
static uint8_t root_ep_ready = 0;

/* Η μέθοδος POST του πόρου /telemetry δέχεται τηλεμετρία από τους αισθητήρες */
/*---------------------------------------------------------------------------*/
/* CoAP Resource Handler on Node 1 (RPL Root / Fog Gateway)                  */
/*---------------------------------------------------------------------------*/
static void res_telemetry_post_handler(coap_message_t *request,
                                       coap_message_t *response,
                                       uint8_t *buffer,
                                       uint16_t preferred_size,
                                       int32_t *offset);

RESOURCE(res_telemetry,
         "title=\"Industrial Telemetry Ingestion\";rt=\"Telemetry\"",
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
  /* Διαβάζουμε το payload μόνο αν έχει σταλεί έγκυρα δεδομένα */
  const uint8_t *payload = NULL;
  int datalen = coap_get_payload(request, &payload);

  if(datalen <= 0 || payload == NULL) {
    coap_set_status_code(response, BAD_REQUEST_4_00);
    return;
  }

  char rx_buf[96];
  /* Περιορίζουμε το μήκος για να αποφύγουμε υπερχείλιση του buffer */
  uint16_t len = (uint16_t)datalen < sizeof(rx_buf) - 1 ? (uint16_t)datalen : sizeof(rx_buf) - 1;
  memcpy(rx_buf, payload, len);
  rx_buf[len] = '\0';

  /* Parse compact numeric CoAP payload: node_id|seq|temp_x100|vib_x100|bat */
  unsigned int src_id = 0, seq = 0, bat = 100;
  int temp_x100 = 0, vib_x100 = 0;

  int fields = sscanf(rx_buf, "%u|%u|%d|%d|%u",
                      &src_id, &seq, &temp_x100, &vib_x100, &bat);

  if(fields == 5) {
    radio_value_t last_rssi = -90;
    NETSTACK_RADIO.get_value(RADIO_PARAM_LAST_RSSI, &last_rssi);
    unsigned int ttl = UIP_IP_BUF->ttl;
    unsigned int hops = (ttl <= 64 && ttl > 0) ? (64 - ttl + 1) : 1;

    /* Εκτύπωση της τηλεμετρίας για αποθήκευση στα αρχεία πειράματος */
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
/* CoAP /battery Resource Handler on Node 1 (Periodic Battery & Health)      */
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

  /* Format: node_id|bat_seq|bat_pct|mv|tx_duty_x100 */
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

/*---------------------------------------------------------------------------*/
/* CoAP Client Response Callback                                             */
/*---------------------------------------------------------------------------*/
static void
client_response_handler(coap_message_t *response)
{
  /* Εμφανίζουμε μήνυμα μόνο όταν λήξει το χρονικό όριο του CoAP αιτήματος */
  if(response == NULL) {
    LOG_WARN("Node %u CoAP request timed out\n", node_id);
  }
}

/*---------------------------------------------------------------------------*/
/* Energest Logging Helper                                                   */
/*---------------------------------------------------------------------------*/
static void
log_energest_metrics(void)
{
  /* Συγχρονίζουμε και διαβάζουμε τους μετρητές ενεργειακής κατανάλωσης */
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
/* Main Process                                                              */
/*---------------------------------------------------------------------------*/
PROCESS(sensor_node_process, "Industrial WSN CoAP Sensor Node");
AUTOSTART_PROCESSES(&sensor_node_process);

PROCESS_THREAD(sensor_node_process, ev, data)
{
  /* Μεταβλητές που διατηρούν την κατάσταση ανάμεσα σε επαναλήψεις της διαδικασίας */
  static struct etimer periodic_timer;
  static uint16_t seq_num = 0;
  static uint16_t cycle_count = 0;
  static uint8_t battery = 100;
  static coap_message_t request[1];
  static char tx_buf[96];
  uip_ipaddr_t root_ip;

  PROCESS_BEGIN();

  /* Ο κόμβος 1 λειτουργεί ως RPL root και CoAP πύλη */
  if(node_id == ROOT_NODE_ID) {
    NETSTACK_ROUTING.root_start();
    coap_activate_resource(&res_telemetry, "telemetry");
    coap_activate_resource(&res_battery, "battery");
    LOG_INFO("Node %u configured as RPL Root + CoAP Fog Gateway (/telemetry, /battery)\n", node_id);
  } else {
    LOG_INFO("Node %u started as CoAP Sensor Client. Waiting for RPL DAG...\n", node_id);
  }

  /* Initial jittered timer to prevent synchronized startup collisions */
  etimer_set(&periodic_timer, SEND_INTERVAL + (random_rand() % (3 * CLOCK_SECOND)));

  /* Περιοδική εκτέλεση αποστολής και καταγραφής μετρήσεων */
  while(1) {
    PROCESS_WAIT_EVENT_UNTIL(etimer_expired(&periodic_timer));
    cycle_count++;

    /* Μόνο οι αισθητήρες αποστέλλουν τηλεμετρία προς το root */
    if(node_id != ROOT_NODE_ID) {
      if(NETSTACK_ROUTING.node_is_reachable() && NETSTACK_ROUTING.get_root_ipaddr(&root_ip)) {
        if(!root_ep_ready) {
          uip_ipaddr_copy(&root_ep.ipaddr, &root_ip);
          root_ep.port = UIP_HTONS(COAP_DEFAULT_PORT);
          root_ep.secure = false;
          root_ep_ready = 1;
        }

        seq_num++;

        /* Simulate realistic industrial telemetry dynamics:
         * ~85% Routine nominal operation
         * ~8% Moderate drift / warning
         * ~7% Critical emergency (overheat or severe bearing vibration)
         */
        int temp_x100;
        int vib_x100;
        const char *gt_label = "NORMAL";
        unsigned int dice = random_rand() % 100;

        /* Επιλέγουμε ψευδοτυχαίο σενάριο λειτουργίας ανάλογα με το ζάρι */
        if(dice < 4) {
          /* Critical Thermal Overheat */
          temp_x100 = 8200 + (random_rand() % 1500); /* 82.0C - 97.0C */
          vib_x100 = 150 + (random_rand() % 120);    /* 1.5g - 2.7g */
          gt_label = "CRITICAL";
        } else if(dice < 7) {
          /* Critical Mechanical Shock / Vibration */
          temp_x100 = 3600 + (random_rand() % 700);  /* 36.0C - 43.0C */
          vib_x100 = 550 + (random_rand() % 350);    /* 5.5g - 9.0g */
          gt_label = "CRITICAL";
        } else if(dice < 15) {
          /* Moderate Drift Warning */
          temp_x100 = 4400 + (random_rand() % 1200); /* 44.0C - 56.0C */
          vib_x100 = 200 + (random_rand() % 150);    /* 2.0g - 3.5g */
          gt_label = "WARNING";
        } else {
          /* Routine Nominal Operation */
          temp_x100 = 2200 + (random_rand() % 500);  /* 22.0C - 27.0C */
          vib_x100 = 15 + (random_rand() % 35);      /* 0.15g - 0.50g */
          gt_label = "NORMAL";
        }

        /* Μειώνουμε την προσομοιωμένη μπαταρία κάθε 20 σειριακά μηνύματα */
        if(seq_num % 20 == 0 && battery > 10) {
          battery--;
        }

        /* Compact numeric payload ONLY (no ground-truth label sent over air) */
        snprintf(tx_buf, sizeof(tx_buf), "%u|%u|%d|%d|%u",
                 node_id, seq_num, temp_x100, vib_x100, battery);

        /* Log RPL parent link quality (RSSI in dBm, ETX x128, Rank) */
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

        /* Log TX and Ground Truth locally for offline PDR & F1 evaluation */
        printf("MTR|TX|%u|%u|%s\n", node_id, seq_num, gt_label);

        coap_init_message(request, COAP_TYPE_CON, COAP_POST, 0);
        coap_set_header_uri_path(request, "telemetry");
        coap_set_payload(request, (uint8_t *)tx_buf, strlen(tx_buf));

        /* Αποστολή αξιόπιστου CoAP αιτήματος προς τη πύλη */
        COAP_BLOCKING_REQUEST(&root_ep, request, client_response_handler);
      } else {
        LOG_INFO("Node %u waiting for RPL route...\n", node_id);
      }
    }

    /* Αναφορά κατανάλωσης ενέργειας & αποστολή CoAP battery status ανά μεγάλο διάστημα (~30-35s) */
    if(cycle_count % ENERGY_REPORT_CYCLES == 0) {
      log_energest_metrics();
    }

    if(node_id != ROOT_NODE_ID && (cycle_count % BATTERY_REPORT_CYCLES == 0) && root_ep_ready) {
      static uint16_t bat_seq = 0;
      bat_seq++;

      unsigned long long total = (unsigned long long)ENERGEST_GET_TOTAL_TIME();
      unsigned long long tx_t = (unsigned long long)energest_type_time(ENERGEST_TYPE_TRANSMIT);
      unsigned int tx_duty_x100 = (total > 0) ? (unsigned int)((tx_t * 10000ULL) / total) : 0;
      unsigned int mv = 2400 + (unsigned int)battery * 9; /* 2400 mV (0%) .. 3300 mV (100%) */

      snprintf(tx_buf, sizeof(tx_buf), "%u|%u|%u|%u|%u",
               node_id, bat_seq, (unsigned int)battery, mv, tx_duty_x100);

      printf("MTR|BAT_TX|%u|%u|%u\n", node_id, bat_seq, (unsigned int)battery);

      coap_init_message(request, COAP_TYPE_CON, COAP_POST, 0);
      coap_set_header_uri_path(request, "battery");
      coap_set_payload(request, (uint8_t *)tx_buf, strlen(tx_buf));
      COAP_BLOCKING_REQUEST(&root_ep, request, client_response_handler);
    }

    etimer_set(&periodic_timer, SEND_INTERVAL + (random_rand() % (2 * CLOCK_SECOND)));
  }

  PROCESS_END();
}
