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

if __name__ == '__main__':
    helpers.run_tests()
