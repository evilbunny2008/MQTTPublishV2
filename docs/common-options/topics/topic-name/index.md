---
title: topic-name
parent: Topics
nav_order: 1
---

## [[[topic-name]]] sections

### publish

Controls if the topic is published.
Valid values are `true` or `false`.
The default value is `true`.

### type

The format of the MQTT payload.
Valid values are `individual`, `json`, or `keyword`.
The default value is `json`.

### binding

The WeeWX event binding.
Valid values are `loop`, `archive`, or `loop, archive`.
The default value is `archive, loop`.

### qos

The QOS level to publish to.
The default value is `0`.

### retain

The MQTT retain flag.
Valid values are `true` or `false`.
The default value is `false`.

### unit_system

The unit system for data published to this topic.
The default value is `US`.

### round

The number of decimals to round the data to, after converting it to `unit`.
Can also be set in the `[MQTTPublishV2]` section, and for a single field.
The default is not to round.

### minimum_interval

When set, only the fields that have changed are published, with all of them being published once every `minimum_interval` minutes.
Can also be set in the `[MQTTPublishV2]` section.
The default value is `0`, which always publishes all of the fields.

*Note:* Whatever reads a `json` or `keyword` topic has to cope with fields being left out.
It is best not to use this together with `retain` for these types, as the retained message will often have only a few of the fields.

### suppression_threshold

How much a value has to differ from the last one published to count as changed. Only used with `minimum_interval`.
Can also be set in the `[MQTTPublishV2]` section, and for a single field.
The default value is `0`, which publishes any change.
