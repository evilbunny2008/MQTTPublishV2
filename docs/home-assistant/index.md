---
title: Home Assistant
nav_order: 3
---

## The `[[home_assistant]]` section

Uses Home Assistant's [MQTT device discovery](https://www.home-assistant.io/integrations/mqtt/#device-discovery-payload)
to create a sensor for each field that is published to the listed topics.
Names, units and device classes are worked out from WeeWX, including those of the period and minmax fields,
such as `day_outTemp_max`.

```text
[MQTTPublishV2]
    [[home_assistant]]
        enable = true

        [[[devices]]]
            # The device id, letters, digits, '_' and '-' only
            [[[[weewx]]]]
                topics = website/loop, website/stats

                [[[[[device]]]]]
                    name = Weather Station
```

Each topic must also be in `[[topics]]`, with a `type` of `json` or `individual`.
If a field is published to more than one of the topics, the sensor uses whichever topic is published first.
When `[[lwt]]` is configured, it is used for the availability of the sensors.

### `[[home_assistant]]` options

|Option                |Default               |Description                                             |
|----------------------|----------------------|--------------------------------------------------------|
|enable                |true                  |Whether discovery is enabled.                           |
|discovery_topic_prefix|homeassistant         |The discovery prefix configured in Home Assistant.      |
|birth_topic           |homeassistant/status  |Topic Home Assistant announces itself on.               |
|birth_payload         |online                |Payload that causes the discovery messages to be resent.|
|qos                   |0                     |The QoS used to subscribe to `birth_topic`.             |

The broker must allow the MQTT user to subscribe to `birth_topic` and publish to `homeassistant/device/#`.

### Device options

|Option       |Default|Description                              |
|-------------|-------|-----------------------------------------|
|enable       |true   |Whether the device is enabled.           |
|topics       |       |Required, the topics to create sensors of.|
|ignore_fields|       |Fields that do not get a sensor.         |
|qos          |0      |The QoS of the discovery message.        |
|retain       |false  |Whether the discovery message is retained.|

`[[[[[device]]]]]` and `[[[[[origin]]]]]` are passed to Home Assistant as they are.

`[[[[[component_data]]]]]` overrides or adds to the settings of the sensors, `defaults` applies to all of them:

```text
                [[[[[component_data]]]]]
                    [[[[[[defaults]]]]]]
                        expire_after = 900
                    [[[[[[outTemp]]]]]]
                        name = Backyard
                        icon = mdi:thermometer
```
