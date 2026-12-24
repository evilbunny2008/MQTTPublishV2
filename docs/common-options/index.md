---
title: Configuring MQTTPublishV2
nav_order: 2
---

There are three major pieces to the MQTTPublishV2 configuration.

## The `[MQTTPublishV2]` section

This configures the MQTT connection and any necessary WeeWX options.

### enable

Whether the service is enabled or not.
Valid values are `true` or `false`.
The default value is `true`.

### data_binding

The WeeWX data_binding to use when calculating aggregates.
The default value is `wx_binding`.

### log_mqtt

Controls the MQTT logging.
Valid values are `true` or `false`.
The default value is `true`.

### min_delay

The number of seconds to wait before trying to reconnect.
The wait doubles with each failed attempt, up to `max_delay`. There is no limit to the number of attempts.
Data is kept until there is a connection again.
The default value is `1`.

### max_delay

The maximum number of seconds to wait before trying to reconnect.
The default value is `60`.

### wait_for_inflight

The maximum number of seconds to wait, when WeeWX is stopped, for the broker to confirm the last messages.
Only applies to messages with a `qos` of `1` or `2`.
The default value is `2`.

### max_retries, wait_between_retries

No longer used, see `min_delay` and `max_delay`.

### max_thread_restarts

The total number of times to attempt to start the publishing thread.
The default is `2`.

### clientid

The clientid to connect with.
The default value is `MQTTPublishV2-xxxx`, where xxxx is a random number between 1000 and 9999.

### host

The MQTT server.
The default value is `localhost`.

### keepalive

Maximum period in seconds allowed between communications with the broker.
The default value is `60`.

### port

The port to connect to.
The default value is `1883`.

### protocol

The MQTT protocol to use.
Valid values are `MQTTv31`, `MQTTv311`, or `MQTTv5`.
The default value is `MQTTv311`.

### username

The username for broker authentication.
The default value is `None`.

### password

The password for broker authentication.
The default is `None`.
