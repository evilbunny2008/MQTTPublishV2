#    Copyright (c) 2026 Rich Bell <bellrichm@gmail.com>
#
#    See the file LICENSE.txt for your full rights.
#

# pylint: disable=wrong-import-order
# pylint: disable=missing-module-docstring, missing-class-docstring, missing-function-docstring
# pylint: disable=invalid-name
import unittest
from unittest import mock

import helpers

import configobj
import json
import random
import time

import user.MQTTPublishV2

class TestPublishWeeWXThread(unittest.TestCase):
    def test_update_record(self):
        SUT = user.MQTTPublishV2.PublishWeeWXThread(mock.Mock(), (None, {}), (None, None), None)

        topic_dict = {
            'unit_system': 1,
            'fields': {
                'outTemp': {'name': 'outTemp'},
                'windDir': {'name': 'windDir', 'conversion_type': 'integer'},
                'windDir_str': {'name': 'windDir', 'conversion_type': 'ordinal_compass'},
                'inTemp': {'name': 'inTemp', 'ignore': True},
                'UV': {'name': 'UV'},
                'radiation': {'name': 'radiation', 'publish_none_value': True},
            },
        }
        record = {
            'dateTime': time.time(),
            'usUnits': 1,
            'outTemp': 70.5,
            'windDir': 90.0,
            'inTemp': 68.0,
            'UV': None,
            'radiation': None,
            'barometer': 30.1,  # not in fields, so not published
        }

        self.assertDictEqual(SUT.update_record(topic_dict, record), {
            'outTemp': 70.5,
            'windDir': 90,
            'windDir_str': 'E',
            'radiation': None,
        })

    def test_update_field(self):
        mock_logger = mock.Mock()
        SUT = user.MQTTPublishV2.PublishWeeWXThread(mock_logger, (None, {}), (None, None), None)

        field1 = helpers.random_string()

        topic_dict = {
            'unit_system': 1,
            'fields': {
                field1: {
                    'unit': 'foobar',
                    'append_unit_label': True,
                    'conversion_type': 'float',
                    'format_string': '%s'
                }
            },
        }

        updated_record = {
            field1: random.random(),
            'usUnits': 1,
        }
        converted_value = random.random()
        unit_type = helpers.random_string()

        with mock.patch.object(user.MQTTPublishV2.weewx.units,
                               'getStandardUnitType',
                               return_value=(unit_type, helpers.random_string())):
            with mock.patch.object(user.MQTTPublishV2.weewx.units, 'convert', return_value=[converted_value]):

                (name, value) = SUT.update_field(mock_logger,
                                                 topic_dict,
                                                 topic_dict['fields'][field1],
                                                 field1,
                                                 updated_record[field1],
                                                 updated_record['usUnits'])

                self.assertEqual(name, f"{field1}_{topic_dict['fields'][field1]['unit']}")
                self.assertEqual(value, converted_value)

    def test_format_string(self):
        topic_dict = {'unit_system': 1, 'append_unit_label': False, 'conversion_type': 'string', 'format': '%.2f'}
        for (field_dict, expected) in (({'format_string': '%.1f'}, '70.5'), ({}, '70.46')):
            (_, value) = user.MQTTPublishV2.PublishWeeWXThread.update_field(
                mock.Mock(), topic_dict, field_dict, 'outTemp', 70.456, 1)
            self.assertEqual(value, expected)

    def test_round(self):
        topic_dict = {'unit_system': 1, 'append_unit_label': False}
        for (value, field_dict, expected) in ((5.000000004, {'round': 1}, 5.0),
                                              (5.26, {'round': 1, 'conversion_type': 'string', 'format_string': '%s'}, '5.3'),
                                              (5.26, {'round': None}, 5.26),
                                              (5, {'round': 1}, 5),
                                              (None, {'round': 1}, None)):
            (_, result) = user.MQTTPublishV2.PublishWeeWXThread.update_field(
                mock.Mock(), topic_dict, field_dict, 'outTemp', value, 1)
            self.assertEqual(result, expected)

class TestMinimumInterval(unittest.TestCase):
    def publish(self, records, data_type='json', **options):
        """ Publish the records and return the messages sent for each of them. """
        config = configobj.ConfigObj({'topics': {'topic': {
            'type': data_type, 'binding': 'loop', 'append_unit_label': False, **options,
            'fields': {'outTemp': {'suppression_threshold': 0.5}, 'UV': {}, 'windDir': {'conversion_type': 'ordinal_compass'}}}}})
        service = user.MQTTPublishV2.MQTTPublish.__new__(user.MQTTPublishV2.MQTTPublish)
        service.logger = mock.Mock()
        (topics, _) = service.configure_topics(config)

        SUT = user.MQTTPublishV2.PublishWeeWXThread(mock.Mock(), (None, {}), (topics, {}), None)
        messages = []
        for (time_stamp, record) in records:
            SUT.publisher = mock.Mock()
            SUT.publish_row(time_stamp, {'usUnits': 1, **record}, topics)
            messages.append({call.args[3]: call.args[4] for call in SUT.publisher.publish_message.call_args_list})
        return messages

    RECORDS = [
        (600, {'outTemp': 70.0, 'UV': 1, 'windDir': 90}),
        (610, {'outTemp': 70.4, 'UV': 1, 'windDir': 91}),  # within the threshold, and still E
        (620, {'outTemp': 70.6, 'UV': 2, 'windDir': 180}),  # compared to what was published, not to the record before
        (630, {'outTemp': 70.6, 'UV': 2, 'windDir': 180}),
        (900, {'outTemp': 70.6, 'UV': 2, 'windDir': 180}),  # the next interval
    ]

    def test_only_changes(self):
        messages = [json.loads(m['topic']) if m else None for m in self.publish(self.RECORDS, minimum_interval=5)]
        self.assertEqual(messages, [
            {'outTemp': 70.0, 'UV': 1, 'windDir': 'E'},
            None,
            {'outTemp': 70.6, 'UV': 2, 'windDir': 'S'},
            None,
            {'outTemp': 70.6, 'UV': 2, 'windDir': 'S'},
        ])

    def test_individual(self):
        messages = self.publish(self.RECORDS[:2] + [(620, {'outTemp': 70.4, 'UV': 5, 'windDir': 90})],
                                data_type='individual', minimum_interval=5)
        self.assertEqual(messages[1:], [{}, {'topic/UV': 5}])

    def test_off_by_default(self):
        self.assertTrue(all(self.publish(self.RECORDS)))

if __name__ == '__main__':
    helpers.run_tests()
