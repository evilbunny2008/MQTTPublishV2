#    Copyright (c) 2026 Rich Bell <bellrichm@gmail.com>
#
#    See the file LICENSE.txt for your full rights.
#
#    Adapted for MQTTPublishV2 from the MQTTConfigHA plugin of
#    https://github.com/weewx-mqtt/publish

"""
Home Assistant MQTT device discovery for MQTTPublishV2.

https://www.home-assistant.io/integrations/mqtt/#device-discovery-payload
"""

import json
import re
import threading

import weewx.defaults
import weewx.units

from weeutil.weeutil import to_bool, to_int, to_list

# WeeWX units to the unit names Home Assistant expects
HA_UNITS = {
    "cm": "cm",
    "cm_per_hour": "cm/h",
    "dB": "dB",
    "degree_C": "°C",
    "degree_F": "°F",
    "degree_K": "K",
    "degree_compass": "°",
    "foot": "ft",
    "hPa": "hPa",
    "hour": "h",
    "inHg": "inHg",
    "inch": "in",
    "inch_per_hour": "in/h",
    "kPa": "kPa",
    "kilowatt": "kW",
    "kilowatt_hour": "kWh",
    "km": "km",
    "km_per_hour": "km/h",
    "km_per_hour2": "km/h",
    "knot": "kn",
    "knot2": "kn",
    "lux": "lx",
    "mbar": "mbar",
    "meter": "m",
    "meter_per_second": "m/s",
    "meter_per_second2": "m/s",
    "microgram_per_meter_cubed": "μg/m³",
    "mile": "mi",
    "mile_per_hour": "mph",
    "mile_per_hour2": "mph",
    "minute": "min",
    "mm": "mm",
    "mmHg": "mmHg",
    "mm_per_hour": "mm/h",
    "percent": "%",
    "ppm": "ppm",
    "second": "s",
    "volt": "V",
    "watt": "W",
    "watt_hour": "Wh",
    "watt_per_meter_squared": "W/m²",
}

# WeeWX unit groups to Home Assistant device classes
GROUP_DEVICE_CLASSES = {
    "group_altitude": "distance",
    "group_db": "sound_pressure",
    "group_deltatime": "duration",
    "group_distance": "distance",
    "group_elapsed": "duration",
    "group_illuminance": "illuminance",
    "group_interval": "duration",
    "group_power": "power",
    "group_pressure": "atmospheric_pressure",
    "group_radiation": "irradiance",
    "group_rain": "precipitation",
    "group_rainrate": "precipitation_intensity",
    "group_speed": "wind_speed",
    "group_speed2": "wind_speed",
    "group_temperature": "temperature",
    "group_volt": "voltage",
}

# Observations whose unit group alone does not identify the device class
OBSERVATION_DEVICE_CLASSES = {
    "co": "carbon_monoxide",
    "co2": "carbon_dioxide",
    "pm10_0": "pm10",
    "pm1_0": "pm1",
    "pm2_5": "pm25",
    "snowDepth": "distance",
}

# Splits names such as last_month_outTemp_maxtime into period, observation and statistic
STATISTIC_NAME = re.compile(
    r"^(?:(?P<period>day|yesterday|last_month|month|last_year|year|alltime)_)?"
    r"(?P<observation>.+?)"
    r"(?:_(?P<statistic>sum|mintime|maxtime|mindir|maxdir|min|max|avg|vecdir|gustdir))?"
    r"(?P<text>_str)?$")

STATISTIC_LABELS = {
    "sum": "Total",
    "min": "Minimum",
    "mintime": "Minimum Time",
    "mindir": "Minimum Direction",
    "max": "Maximum",
    "maxtime": "Maximum Time",
    "maxdir": "Maximum Direction",
    "avg": "Average",
    "vecdir": "Vector Direction",
    "gustdir": "Gust Direction",
}


class HomeAssistant:
    """ Build and publish the Home Assistant discovery messages. """

    def __init__(self, logger, ha_dict, lwt_dict, topics, labels=None):
        """ topics is a list of the configured topic dictionaries, ie loop and archive. """
        self.logger = logger
        self.labels = labels or {}
        # update is called by the publishing thread and on_message by paho's network thread.
        # It must not be held while calling paho.
        self.lock = threading.Lock()

        self.qos = to_int(ha_dict.get("qos", 0))
        self.birth_topic = ha_dict.get("birth_topic", "homeassistant/status")
        self.birth_payload = ha_dict.get("birth_payload", "online")
        self.discovery_prefix = ha_dict.get("discovery_topic_prefix", "homeassistant")

        topic_types = {}
        for topic_dict in topics:
            for topic in topic_dict:
                topic_types[topic] = topic_dict[topic]["type"]

        self.devices = {}
        for device_id, device_dict in ha_dict.get("devices", {}).items():
            if to_bool(device_dict.get("enable", True)):
                self.devices[device_id] = self._configure_device(device_id, device_dict, lwt_dict, topic_types)

        if not self.devices:
            raise ValueError("[[home_assistant]] needs at least one enabled device in [[[devices]]].")

    @staticmethod
    def get_labels(config_dict):
        """ Get the observation labels, the WeeWX defaults overridden by [StdReport] [[Defaults]]. """
        labels = dict(weewx.defaults.defaults.get("Labels", {}).get("Generic", {}))
        defaults = config_dict.get("StdReport", {}).get("Defaults", {})
        labels.update(defaults.get("Labels", {}).get("Generic", {}))
        return labels

    @staticmethod
    def _configure_device(device_id, device_dict, lwt_dict, topic_types):
        """ Validate the configuration of a device and build its discovery message, without any components. """
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", device_id):
            raise ValueError(f"Invalid Home Assistant device id, {device_id}. Use only letters, digits, '_' and '-'.")

        topics = to_list(device_dict.get("topics", []))
        if not topics:
            raise ValueError(f"'topics' is required for Home Assistant device, {device_id}.")
        for topic in topics:
            if topic not in topic_types:
                raise ValueError(f"Unknown or unpublished topic, {topic}, for Home Assistant device, {device_id}.")
            if topic_types[topic] == "keyword":
                raise ValueError(f"Topic, {topic}, is type keyword, Home Assistant needs json or individual.")

        payload = {
            "device": {"name": device_id, **device_dict.get("device", {}), "identifiers": device_id},
            "origin": {"name": "WeeWX", **device_dict.get("origin", {})},
            "components": {},
        }
        if lwt_dict is not None and to_bool(lwt_dict.get("enable", True)):
            payload["availability"] = [{
                "topic": lwt_dict.get("topic", "status"),
                "payload_available": lwt_dict.get("online_payload", "online"),
                "payload_not_available": lwt_dict.get("offline_payload", "offline"),
            }]

        return {
            "topics": topics,
            "ignore_fields": to_list(device_dict.get("ignore_fields", [])),
            "qos": to_int(device_dict.get("qos", 0)),
            "retain": to_bool(device_dict.get("retain", False)),
            "component_data": device_dict.get("component_data", {}),
            "payload": payload,
        }

    def on_connect(self, client):
        """ Watch for Home Assistant starting, the discovery messages have to be sent again when it does. """
        client.subscribe(self.birth_topic, self.qos)
        self.logger.loginf(f"Subscribed to Home Assistant birth topic, {self.birth_topic}.")

    def on_message(self, client, _userdata, msg):
        """ The MQTT on_message callback. """
        payload = msg.payload.decode("utf-8", errors="replace")
        if msg.topic != self.birth_topic or payload != self.birth_payload:
            return

        self.logger.loginf("Home Assistant is online, sending discovery messages.")
        for device_id, device in self.devices.items():
            with self.lock:
                if not device["payload"]["components"]:
                    continue
                (topic, data) = self._discovery_message(device_id)
            client.publish(topic, data, qos=device["qos"], retain=device["retain"])

    def update(self, publisher, time_stamp, topic, topic_dict, record):
        """ Send the discovery message of each device that has not seen some of the fields in the record before. """
        for device_id, device in self.devices.items():
            if topic not in device["topics"]:
                continue

            components = device["payload"]["components"]
            new_fields = [field for field in record
                          if field not in components and field not in device["ignore_fields"]]
            if not new_fields:
                continue

            with self.lock:
                for field in new_fields:
                    components[field] = self._build_component(device_id, topic, topic_dict, field, record[field])
                (discovery_topic, data) = self._discovery_message(device_id)

            self.logger.loginf(f"Adding to Home Assistant device, {device_id}: {', '.join(new_fields)}")
            publisher.publish_message(time_stamp, device["qos"], device["retain"], discovery_topic, data)

    def _discovery_message(self, device_id):
        return (f"{self.discovery_prefix}/device/{device_id}/config",
                json.dumps(self.devices[device_id]["payload"]))

    def _build_component(self, device_id, topic, topic_dict, field, value):
        """ Build the discovery data of a single field. """
        field_dict = topic_dict["fields"].get(field, {})
        individual = topic_dict["type"] == "individual"
        # The observation in the WeeWX record, which can be published as a different field
        observation = field_dict.get("name", field)

        component = {
            "platform": "sensor",
            "unique_id": f"{device_id}_{field}",
            "name": self._get_name(field),
            "state_topic": f"{topic}/{field}" if individual else topic,
        }

        (unit, group) = weewx.units.getStandardUnitType(topic_dict["unit_system"], observation)
        unit = field_dict.get("unit") or unit
        is_text = isinstance(value, str) and field_dict.get("conversion_type") in (None, "ordinal_compass")

        if group == "group_time" and not is_text:
            component["device_class"] = "timestamp"
            if individual:
                component["value_template"] = "{{ as_datetime(value | float) if value else none }}"
            else:
                # A message does not always have all of the fields, keep the current value when it doesn't
                component["value_template"] = (f"{{% if '{field}' in value_json %}}{{% set ts = value_json['{field}'] %}}"
                                               "{{ as_datetime(ts | float) if ts else none }}"
                                               "{% else %}{{ this.state }}{% endif %}")
        else:
            if individual:
                component["value_template"] = "{{ value }}"
            else:
                component["value_template"] = f"{{{{ value_json['{field}'] | default(this.state) }}}}"
            if not is_text:
                component.update(self._get_classes(observation, unit, group, value))

        component_data = self.devices[device_id]["component_data"]
        component.update(component_data.get("defaults", {}))
        component.update(component_data.get(field, {}))
        return component

    @staticmethod
    def _get_classes(observation, unit, group, value):
        """ Get the unit, device class and state class of a numeric field. """
        classes = {}
        match = STATISTIC_NAME.match(observation)
        base = match["observation"]

        ha_unit = HA_UNITS.get(unit)
        device_class = None
        # Home Assistant rejects a device class that has the wrong unit, or none
        if ha_unit is not None:
            classes["unit_of_measurement"] = ha_unit
            device_class = OBSERVATION_DEVICE_CLASSES.get(base, GROUP_DEVICE_CLASSES.get(group))
            if group == "group_percent" and "humid" in base.lower():
                device_class = "humidity"
            elif group == "group_direction" and "wind" in base.lower():
                device_class = "wind_direction"
        if device_class is not None:
            classes["device_class"] = device_class

        if match["period"] or match["statistic"]:
            # Statistics of a statistic are of no use, other than for the totals that are still growing
            if match["statistic"] == "sum" and match["period"] in ("day", "month", "year", "alltime"):
                classes["state_class"] = "total_increasing"
        elif device_class == "wind_direction":
            classes["state_class"] = "measurement_angle"
        elif group is not None or (isinstance(value, (int, float)) and not isinstance(value, bool)):
            classes["state_class"] = "measurement"

        return classes

    def _get_name(self, field):
        """ Get a readable name, for example 'Outside Temperature Maximum (last month)'. """
        if field in self.labels:
            return self.labels[field]

        match = STATISTIC_NAME.match(field)
        name = self.labels.get(match["observation"], match["observation"])
        if match["statistic"]:
            name = f"{name} {STATISTIC_LABELS[match['statistic']]}"
        if match["text"]:
            name = f"{name} Compass"
        if match["period"]:
            name = f"{name} ({match['period'].replace('_', ' ')})"
        return name
