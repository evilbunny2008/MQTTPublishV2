<!-- markdownlint-disable first-line-heading  -->

## Description

A WeeWX service that publishes loop and archive data to multiple MQTT topics.

Currently MQTT payloads of json, keyword (field1=value, field2=value..), and individual (each topic contains a single observation) are supported.

This repo was forked from [weewx-mqtt/publish](https://github.com/weewx-mqtt/publish) and has since gone its own way,
the configuration of the two is not interchangeable.

## Features

- Publish to any number of topics, each with its own fields, units, format, QoS and retain settings.
- Publish one observation as several fields, for example `windDir` in degrees and as a compass point.
- Publish daily, monthly, yearly and all time statistics, see [Statistics](#statistics).
- [Home Assistant discovery](home-assistant/index.md), so the published data shows up in Home Assistant by itself.
- Optionally publish only [what has changed](common-options/topics/topic-name/index.md#minimum_interval).
- Reconnects by itself, and then sends the data collected in the meantime.
  With a `qos` of `0`, a message sent just as the connection is lost can still go missing.
- [TLS](common-options/tls.md) and [last will](common-options/lwt.md) support.

## Prerequisites

|Prerequisite                                                   |Version                  |
|---------------------------------------------------------------|-------------------------|
|[WeeWX](https://www.weewx.com)                                 |5.0.0 or higher          |
|[Python](https://www.python.org)                               |3.9.13 or higher         |
|[Paho MQTT Python client](https://pypi.org/project/paho-mqtt/) |1.6.1 or higher          |
|[MQTT](https://mqtt.org)                                       |3.1, 3.1.1, 5 or higher. |

*Note:* Early versions of Python 3 may work, but have not been explicitly tested.

*Note:* Not all 'supported' versions of the Paho MQTT client have been tested.

*Note:* Not all 'supported' versions of MQTT have been tested.

## Installing

This extension is installed using the [weectl extension utility](https://www.weewx.com/docs/5.0/utilities/weectl-extension/).
A release can be installed with the invocation

```shell
weectl extension install https://github.com/evilbunny2008/MQTTPublishV2/archive/refs/tags/vX.Y.Z.zip
```

where X.Y.Z is the release.
The list of releases can be found at [https://github.com/evilbunny2008/MQTTPublishV2/releases](https://github.com/evilbunny2008/MQTTPublishV2/releases).

The version under development can be installed from the main branch using the following invocation

```shell
weectl extension install https://github.com/evilbunny2008/MQTTPublishV2/archive/main.zip
```

Where `main` is the branch name.

*Note:* WeeWX 'package' installs add the user that performed the install to the `weewx` group.
This means that this user should not need to use `sudo` to install the `MQTTPublishV2` extension.
**But** in order for this update to the `weewx` group to take effect, the user has to have logged out/in at least once or use one of the other methods that can be found on the web

*Note:* WeeWX pip installs that install WeeWX into a `Python virtual environment`, must 'activate' the environment before performing the install. A typical invocation would look like this.

```shell
source ~/weewx-venv/bin/activate
```

Restart WeeWX after installing or upgrading.

## Configuring

The options go in the `[MQTTPublishV2]` section of `weewx.conf`. A small example:

```text
[MQTTPublishV2]
    host = localhost
    port = 1883
    username = weewx
    password = PASSWORD

    [[topics]]
        [[[weather/loop]]]
            type = json
            binding = loop
            unit_system = METRICWX

            [[[[fields]]]]
                [[[[[dateTime]]]]]
                [[[[[outTemp]]]]]
                [[[[[windSpeed]]]]]
                    unit = km_per_hour
```

Only the fields listed in `[[[[fields]]]]` are published.
Leave `username` and `password` out, or blank, if the broker allows anonymous access.
Set `log_mqtt = true` to log what the MQTT client is doing.

See [weewx-sample.conf](https://github.com/evilbunny2008/MQTTPublishV2/blob/main/weewx-sample.conf) for a full example.

### Statistics

Topics with an `archive` binding can publish statistics, such as `day_outTemp_max` and `month_rain_sum`:

```text
        [[[weather/stats]]]
            type = json
            binding = archive
            unit_system = METRICWX
            minmax = both
            day = true
            month = true

            [[[[fields]]]]
                [[[[[outTemp]]]]]
                [[[[[rain]]]]]
                    minmax = sum
```

- The periods are `day`, `yesterday`, `month`, `last_month`, `year`, `last_year` and `alltime`.
- `minmax` is one of `min`, `max`, `both` or `sum`. The minimum and maximum come with the time they happened.
- Both can be set for the topic, and changed for a single field.

MQTTPublishV2 publishes these values, but does not calculate them.
They need to be in the archive record already, which is what the
[AggregatedValues](https://github.com/evilbunny2008/AggregatedValues) extension is for.
The `rain_since_last_archive` and `ET_since_last_archive` fields in the sample come from
[SinceLastArchiveAccumulator](https://github.com/evilbunny2008/SinceLastArchiveAccumulator).

### Home Assistant

```text
[MQTTPublishV2]
    [[home_assistant]]
        [[[devices]]]
            [[[[weewx]]]]
                topics = weather/loop, weather/stats
```

Creates a Home Assistant device with a sensor for each field published to those topics.
See [Home Assistant discovery](home-assistant/index.md) for all of the options.

## Upgrading from 2.2.0 or earlier

- The period settings of a field no longer carry over to the fields after it. Set them for the topic, or for each field.
- `alltime` no longer follows `last_year`, it has to be set if it is wanted.
- `log_mqtt` is now honoured, it was ignored before.
- A connection that the broker refuses, such as for a wrong password, is now logged as an error.
- `max_retries` and `wait_between_retries` are no longer used. Reconnecting is tried until it works, see [`min_delay`](common-options/index.md#min_delay).
- `tls_version` now defaults to `tls` instead of `tlsv12`, so TLS 1.3 is used when the broker supports it. It can be required with `tlsv13`.
- `format_string` of a field is now used, before it was always the `format` of the topic.
