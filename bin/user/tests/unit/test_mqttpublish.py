#    Copyright (c) 2025 Rich Bell <bellrichm@gmail.com>
#
#    See the file LICENSE.txt for your full rights.
#

# pylint: disable=wrong-import-order
# pylint: disable=missing-module-docstring, missing-class-docstring, missing-function-docstring
# pylint: disable=invalid-name

import configobj

import unittest
from unittest import mock

import helpers
import user.MQTTPublishV2

class TestInit(unittest.TestCase):
    def test_PublishWeeWX_stanza_is_deprecated(self):
        mock_engine = mock.Mock()
        config_dict = {
            'MQTTPublishV2': {
                'PublishWeeWX': {
                    'topics': {}
                }
            }
        }
        config = configobj.ConfigObj(config_dict)

        # with mock.patch('user.MQTTPublishV2.mqtt'):
        with mock.patch('user.MQTTPublishV2.weewx.manager'):
            with mock.patch('user.MQTTPublishV2.PublishWeeWXThread'):
                with mock.patch('user.MQTTPublishV2.Logger'):
                    SUT = user.MQTTPublishV2.MQTTPublish(mock_engine, config)
                    SUT.logger.logerr.assert_any_call(
                        "'PublishWeeWX' is deprecated. Move options to top level, '[MQTTPublishV2]'.")

class TestConfigureTopics(unittest.TestCase):
    def test_config_topics(self):
        mock_engine = mock.Mock()
        config_dict = {
            'MQTTPublishV2': {
                'enable': False,
            }
        }
        config = configobj.ConfigObj(config_dict)

        topic1 = helpers.random_string()
        service_dict = {
            'topics': {
                topic1: {},
            },
        }
        service_config = configobj.ConfigObj(service_dict)

        with mock.patch('user.MQTTPublishV2.PublishWeeWXThread'):
            with mock.patch('user.MQTTPublishV2.Logger'):
                SUT = user.MQTTPublishV2.MQTTPublish(mock_engine, config)

                topics_loop, topics_archive = SUT.configure_topics(service_config)

                expected_topics = {
                    topic1: {
                        'qos': 0,
                        'retain': False,
                        'type': 'json',
                        'unit_system': 1,
                        'guarantee_delivery': False,
                        'ignore': False,
                        'append_unit_label': True,
                        'conversion_type': None,
                        'format': '%s',
                        'fields': {}
                    }
                }

                self.assertDictEqual(topics_loop, expected_topics)
                self.assertDictEqual(topics_archive, expected_topics)

    def test_config_topics_with_fields(self):
        mock_engine = mock.Mock()
        config_dict = {
            'MQTTPublishV2': {
                'enable': False,
            }
        }
        config = configobj.ConfigObj(config_dict)

        topic1 = helpers.random_string()
        field1 = helpers.random_string()
        service_dict = {
            'topics': {
                topic1: {
                    'fields': {
                        field1: {},
                    },
                },
            },
        }
        service_config = configobj.ConfigObj(service_dict)

        with mock.patch('user.MQTTPublishV2.PublishWeeWXThread'):
            with mock.patch('user.MQTTPublishV2.Logger'):
                SUT = user.MQTTPublishV2.MQTTPublish(mock_engine, config)

                topics_loop, topics_archive = SUT.configure_topics(service_config)

                expected_topics = {
                    topic1: {
                        'qos': 0,
                        'retain': False,
                        'type': 'json',
                        'unit_system': 1,
                        'guarantee_delivery': False,
                        'ignore': False,
                        'append_unit_label': True,
                        'conversion_type': None,
                        'format': '%s',
                        'fields': {
                            field1: {
                                'name': field1,
                                'unit': None,
                                'group': None,
                                'ignore': False,
                                'publish_none_value': False,
                                'append_unit_label': True,
                                'conversion_type': None,
                                'format_string': '%s'
                            }
                        }
                    }
                }

                self.assertDictEqual(topics_loop, expected_topics)
                self.assertDictEqual(topics_archive, expected_topics)

if __name__ == '__main__':
    helpers.run_tests()
