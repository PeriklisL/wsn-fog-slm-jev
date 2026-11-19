#ifndef PROJECT_CONF_H_
#define PROJECT_CONF_H_

/* Set channel for IEEE 802.15.4 */
#define IEEE802154_CONF_DEFAULT_CHANNEL 26

/* Logging configuration */
#define LOG_CONF_LEVEL_RPL                         LOG_LEVEL_INFO
#define LOG_CONF_LEVEL_TCPIP                       LOG_LEVEL_WARN
#define LOG_CONF_LEVEL_IPV6                        LOG_LEVEL_WARN
#define LOG_CONF_LEVEL_6LOWPAN                     LOG_LEVEL_WARN

/* Buffer sizes */
#define UIP_CONF_BUFFER_SIZE                       1280
#define QUEUEBUF_CONF_NUM                          16

#endif /* PROJECT_CONF_H_ */
