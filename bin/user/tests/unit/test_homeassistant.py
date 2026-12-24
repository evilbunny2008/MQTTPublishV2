#
#    See the file LICENSE.txt for your full rights.
#
# pylint: disable=missing-docstring

import json
import unittest
from unittest import mock

import configobj
import weewx
import weewx.units

import user.MQTTPublishV2
from user.MQTTPublishV2HA import HomeAssistant

CONFIG = """
[topics]
    [[loop]]
        type = json
        binding = loop
        unit_system = METRICWX
        append_unit_label = false
        ignore = false
        [[[fields]]]
            [[[[dateTime]]]]
            [[[[outTemp]]]]
            [[[[outHumidity]]]]
            [[[[UV]]]]
            [[[[windSpeed]]]]
                unit = km_per_hour
            [[[[windDir]]]]
            [[[[windDir_str]]]]
                name = windDir
                conversion_type = ordinal_compass
    [[stats]]
        type = individual
        binding = archive
        unit_system = METRICWX
        append_unit_label = false
        ignore = false
        minmax = both
        day = true
        last_month = true
        [[[fields]]]
            [[[[outTemp]]]]
            [[[[rain]]]]
                minmax = sum
    [[kw]]
        type = keyword
        binding = loop
        [[[fields]]]
            [[[[outTemp]]]]
[home_assistant]
    [[devices]]
        [[[station]]]
            topics = loop, stats
            ignore_fields = UV,
            [[[[device]]]]
                name = Weather Station
            [[[[component_data]]]]
                [[[[[defaults]]]]]
                    expire_after = 900
                [[[[[outTemp]]]]]
                    name = Backyard
"""

LOOP = {"dateTime": 1700000000, "usUnits": weewx.METRICWX, "outTemp": 20.5, "outHumidity": 50,
        "UV": 3, "windSpeed": 5, "windDir": 90}


def configure_topics(config):
    service = user.MQTTPublishV2.MQTTPublish.__new__(user.MQTTPublishV2.MQTTPublish)
    service.logger = mock.Mock()
    return service.configure_topics(config)


class TestHomeAssistant(unittest.TestCase):
    def setUp(self):
        groups = {"day_outTemp_max": "group_temperature", "day_outTemp_maxtime": "group_time",
                  "day_rain_sum": "group_rain", "last_month_rain_sum": "group_rain"}
        for (name, group) in groups.items():
            weewx.units.obs_group_dict[name] = group
            self.addCleanup(weewx.units.obs_group_dict.pop, name)

        self.config = configobj.ConfigObj(CONFIG.splitlines())
        (self.loop, self.archive) = configure_topics(self.config)
        self.thread = user.MQTTPublishV2.PublishWeeWXThread(mock.Mock(), ({}, {}), (self.loop, self.archive), None)
        self.thread.publisher = mock.Mock()

    def get_sut(self, lwt=None):
        labels = HomeAssistant.get_labels({})
        return HomeAssistant(mock.Mock(), self.config["home_assistant"], lwt, [self.loop, self.archive], labels)

    def publish(self, sut, record, topics):
        self.thread.home_assistant = sut
        self.thread.publisher.reset_mock()
        self.thread.publish_row(0, record, topics)
        return [call.args for call in self.thread.publisher.publish_message.call_args_list
                if call.args[3].startswith("homeassistant/")]

    def test_loop_components(self):
        calls = self.publish(self.get_sut({"topic": "status"}), LOOP, self.loop)

        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][3], "homeassistant/device/station/config")
        # Must be sent before the data
        self.assertEqual(self.thread.publisher.publish_message.call_args_list[0].args, calls[0])
        payload = json.loads(calls[0][4])
        self.assertEqual(payload["device"], {"name": "Weather Station", "identifiers": "station"})
        self.assertEqual(payload["availability"][0]["topic"], "status")

        components = payload["components"]
        self.assertNotIn("UV", components)
        self.assertEqual(components["outTemp"], {
            "platform": "sensor", "unique_id": "station_outTemp", "name": "Backyard", "state_topic": "loop",
            "value_template": "{{ value_json['outTemp'] | default(this.state) }}", "unit_of_measurement": "°C",
            "device_class": "temperature", "state_class": "measurement", "expire_after": "900"})
        self.assertEqual(components["outHumidity"]["device_class"], "humidity")
        self.assertEqual(components["windSpeed"]["unit_of_measurement"], "km/h")
        self.assertEqual(components["windDir"]["state_class"], "measurement_angle")
        self.assertEqual(components["dateTime"]["device_class"], "timestamp")
        for key in ("device_class", "state_class", "unit_of_measurement"):
            self.assertNotIn(key, components["windDir_str"])

    def test_statistics(self):
        record = {"dateTime": 1700000000, "usUnits": weewx.METRICWX, "day_outTemp_max": 25.1,
                  "day_outTemp_maxtime": 1700000000, "day_rain_sum": 2, "last_month_rain_sum": 40}
        calls = self.publish(self.get_sut(), record, self.archive)

        components = json.loads(calls[0][4])["components"]
        self.assertEqual(components["day_outTemp_max"]["name"], "Outside Temperature Maximum (day)")
        self.assertEqual(components["day_outTemp_max"]["state_topic"], "stats/day_outTemp_max")
        self.assertEqual(components["day_outTemp_max"]["device_class"], "temperature")
        self.assertNotIn("state_class", components["day_outTemp_max"])
        self.assertEqual(components["day_outTemp_maxtime"]["device_class"], "timestamp")
        self.assertEqual(components["day_rain_sum"]["state_class"], "total_increasing")
        self.assertNotIn("state_class", components["last_month_rain_sum"])

    def test_only_sent_for_new_fields(self):
        sut = self.get_sut()
        partial = {k: v for k, v in LOOP.items() if k != "outTemp"}
        self.assertEqual(len(self.publish(sut, partial, self.loop)), 1)
        self.assertEqual(len(self.publish(sut, partial, self.loop)), 0)
        self.assertEqual(len(self.publish(sut, LOOP, self.loop)), 1)
        self.assertEqual(len(self.publish(sut, LOOP, self.loop)), 0)

    def test_birth_message(self):
        sut = self.get_sut()
        client = mock.Mock()
        birth = mock.Mock(topic="homeassistant/status", payload=b"online")

        sut.on_message(client, None, birth)
        client.publish.assert_not_called()

        self.publish(sut, LOOP, self.loop)
        sut.on_message(client, None, mock.Mock(topic="homeassistant/status", payload=b"offline"))
        client.publish.assert_not_called()
        sut.on_message(client, None, birth)
        client.publish.assert_called_once()

    def test_invalid_configuration(self):
        device = self.config["home_assistant"]["devices"]["station"]
        for topics in ("missing", "kw", []):
            device["topics"] = topics
            with self.assertRaises(ValueError):
                self.get_sut()


class TestPeriods(unittest.TestCase):
    @staticmethod
    def get_fields(first, second):
        config = configobj.ConfigObj()
        config["topics"] = {"t": {"binding": "archive", "minmax": "max",
                                  "fields": {"outTemp": first, "inTemp": second}}}
        return configure_topics(config)[1]["t"]["fields"]

    def test_periods_do_not_carry_over(self):
        self.assertEqual(set(self.get_fields({"day": "true"}, {})),
                         {"day_outTemp_max", "day_outTemp_maxtime", "outTemp_max", "outTemp_maxtime", "inTemp"})

    def test_alltime_is_independent_of_last_year(self):
        self.assertIn("alltime_outTemp_max", self.get_fields({"alltime": "true"}, {}))
        self.assertNotIn("alltime_outTemp_max", self.get_fields({"last_year": "true"}, {}))


class TestMissingFields(unittest.TestCase):
    def test_topic_without_fields(self):
        config = configobj.ConfigObj()
        # First on its own, and then after a topic that does have fields
        config["topics"] = {"empty1": {}, "full": {"fields": {"outTemp": {}}}, "empty2": {}}
        for topics in configure_topics(config):
            self.assertEqual(topics["empty1"]["fields"], {})
            self.assertIn("outTemp", topics["full"]["fields"])
            self.assertEqual(topics["empty2"]["fields"], {})


class TestConnectionRefused(unittest.TestCase):
    def test_not_connected(self):
        for (cls, reason) in ((user.MQTTPublishV2.PublisherV1, 5), (user.MQTTPublishV2.PublisherV2, mock.Mock(value=135))):
            sut = cls.__new__(cls)
            sut.logger = mock.Mock()
            sut.connected = False
            sut.on_connect(mock.Mock(), None, {}, reason, None)
            self.assertFalse(sut.connected)
            sut.logger.logerr.assert_called_once()


if __name__ == "__main__":
    unittest.main(exit=False)
