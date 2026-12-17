#ifndef PROJECT_CONF_H_
#define PROJECT_CONF_H_

/* Set channel for IEEE 802.15.4 */
#define IEEE802154_CONF_DEFAULT_CHANNEL            26

/* Enable Energest for WSN radio duty cycle & energy profiling */
#define ENERGEST_CONF_ON                           1

/* Logging configuration */
#define LOG_CONF_LEVEL_RPL                         LOG_LEVEL_WARN
#define LOG_CONF_LEVEL_TCPIP                       LOG_LEVEL_WARN
#define LOG_CONF_LEVEL_IPV6                        LOG_LEVEL_WARN
#define LOG_CONF_LEVEL_6LOWPAN                     LOG_LEVEL_WARN
#define LOG_CONF_LEVEL_COAP                        LOG_LEVEL_WARN

/* CoAP & uIP buffers (sized for 80-node multi-hop expanded factory + outdoor IoT site) */
#define UIP_CONF_BUFFER_SIZE                       1280
#define QUEUEBUF_CONF_NUM                          128
#define COAP_MAX_CHUNK_SIZE                        128
#define COAP_MAX_OPEN_TRANSACTIONS                 24

#endif /* PROJECT_CONF_H_ */
