#    Copyright (c) 2026 Rich Bell <bellrichm@gmail.com>
#
#    See the file LICENSE.txt for your full rights.
#

# pylint: disable=wrong-import-order
# pylint: disable=missing-module-docstring, missing-class-docstring, missing-function-docstring
# pylint: disable=invalid-name

import configobj
import paho.mqtt
import random
import ssl

import unittest
from unittest import mock

import helpers
import mqttstubs

import user.MQTTPublishV2

class PublisherBase(unittest.TestCase):
    class_under_test = object
    protocol_string = None

    def test_get_client(self):
        raise NotImplementedError("test 'test_get_client' is not implemented")

    def test_set_callbacks(self):
        # pylint: disable=no-member

        mock_logger = mock.Mock()
        mock_publisher = mock.Mock()

        config_dict = {
            'protocol': getattr(paho.mqtt.client, self.protocol_string, 0),
            'clientid': helpers.random_string(),
            'log_mqtt': False,
            'username': None,
            'password': None,
            'host': helpers.random_string(),
            'port': random.randint(1, 65535),
            'keepalive': random.randint(1, 30),
        }
        config = configobj.ConfigObj(config_dict)

        with mock.patch('user.MQTTPublishV2.time'):
            with mqttstubs.patch(user.MQTTPublishV2.mqtt, "Client", mqttstubs.ClientStub):
                with mock.patch.object(user.MQTTPublishV2.AbstractPublisher, '_connect'):

                    SUT = self.class_under_test(mock_logger, mock_publisher, config)

                    self.assertNotEqual(SUT.client.on_log, SUT.on_log)
                    self.assertEqual(SUT.client.on_connect, SUT.on_connect)
                    self.assertEqual(SUT.client.on_disconnect, SUT.on_disconnect)
                    self.assertEqual(SUT.client.on_publish, SUT.on_publish)

    def test_set_on_log_callback(self):
        # pylint: disable=no-member

        mock_logger = mock.Mock()
        mock_publisher = mock.Mock()

        config_dict = {
            'protocol': getattr(paho.mqtt.client, self.protocol_string, 0),
            'clientid': helpers.random_string(),
            'log_mqtt': True,
            'username': None,
            'password': None,
            'host': helpers.random_string(),
            'port': random.randint(1, 65535),
            'keepalive': random.randint(1, 30),
        }
        config = configobj.ConfigObj(config_dict)

        with mock.patch('user.MQTTPublishV2.time'):
            with mqttstubs.patch(user.MQTTPublishV2.mqtt, "Client", mqttstubs.ClientStub):
                with mock.patch.object(user.MQTTPublishV2.AbstractPublisher, '_connect'):

                    SUT = self.class_under_test(mock_logger, mock_publisher, config)

                    self.assertEqual(SUT.client.on_log, SUT.on_log)
                    self.assertEqual(SUT.client.on_connect, SUT.on_connect)
                    self.assertEqual(SUT.client.on_disconnect, SUT.on_disconnect)
                    self.assertEqual(SUT.client.on_publish, SUT.on_publish)

    def test_username_set(self):
        mock_logger = mock.Mock()
        mock_publisher = mock.Mock()

        config_dict = {
            'protocol': getattr(paho.mqtt.client, self.protocol_string, 0),
            'clientid': helpers.random_string(),
            'log_mqtt': random.choice([True, False]),
            'username': helpers.random_string(),
            'password': None,
            'host': helpers.random_string(),
            'port': random.randint(1, 65535),
            'keepalive': random.randint(1, 30),
        }
        config = configobj.ConfigObj(config_dict)

        with mock.patch('user.MQTTPublishV2.time'):
            with mqttstubs.patch(user.MQTTPublishV2.mqtt, "Client", mqttstubs.ClientStub):
                with mock.patch.object(user.MQTTPublishV2.AbstractPublisher, '_connect'):
                    with mock.patch.object(user.MQTTPublishV2.mqtt.Client, 'username_pw_set') as mock_username_pw_set:

                        self.class_under_test(mock_logger, mock_publisher, config)

                        mock_username_pw_set.assert_not_called()

    def test_password_set(self):
        mock_logger = mock.Mock()
        mock_publisher = mock.Mock()

        config_dict = {
            'protocol': getattr(paho.mqtt.client, self.protocol_string, 0),
            'clientid': helpers.random_string(),
            'log_mqtt': random.choice([True, False]),
            'username': None,
            'password': helpers.random_string(),
            'host': helpers.random_string(),
            'port': random.randint(1, 65535),
            'keepalive': random.randint(1, 30),
        }
        config = configobj.ConfigObj(config_dict)

        with mock.patch('user.MQTTPublishV2.time'):
            with mqttstubs.patch(user.MQTTPublishV2.mqtt, "Client", mqttstubs.ClientStub):
                with mock.patch.object(user.MQTTPublishV2.AbstractPublisher, '_connect'):
                    with mock.patch.object(user.MQTTPublishV2.mqtt.Client, 'username_pw_set') as mock_username_pw_set:

                        self.class_under_test(mock_logger, mock_publisher, config)

                        mock_username_pw_set.assert_not_called()

    def test_username_password_set(self):
        mock_logger = mock.Mock()
        mock_publisher = mock.Mock()

        config_dict = {
            'protocol': getattr(paho.mqtt.client, self.protocol_string, 0),
            'clientid': helpers.random_string(),
            'log_mqtt': random.choice([True, False]),
            'username': helpers.random_string(),
            'password': helpers.random_string(),
            'host': helpers.random_string(),
            'port': random.randint(1, 65535),
            'keepalive': random.randint(1, 30),
        }
        config = configobj.ConfigObj(config_dict)

        with mock.patch('user.MQTTPublishV2.time'):
            with mqttstubs.patch(user.MQTTPublishV2.mqtt, "Client", mqttstubs.ClientStub):
                with mock.patch.object(user.MQTTPublishV2.AbstractPublisher, '_connect'):
                    with mock.patch.object(user.MQTTPublishV2.mqtt.Client, 'username_pw_set') as mock_username_pw_set:

                        self.class_under_test(mock_logger, mock_publisher, config)

                        mock_username_pw_set.assert_called_once_with(config_dict['username'], config_dict['password'])

    def get_sut(self, **options):
        config_dict = {
            'protocol': getattr(paho.mqtt.client, self.protocol_string, 0),
            'clientid': helpers.random_string(),
            'log_mqtt': False,
            'username': None,
            'password': None,
            'host': helpers.random_string(),
            'port': random.randint(1, 65535),
            'keepalive': random.randint(1, 30),
            'min_delay': 1,
            'max_delay': 60,
            'wait_for_inflight': 0.2,
            **options
        }
        with mqttstubs.patch(user.MQTTPublishV2.mqtt, "Client", mqttstubs.ClientStub):
            with mock.patch.object(mqttstubs.ClientStub, 'connect_async') as self.mock_connect_async:
                with mock.patch.object(mqttstubs.ClientStub, 'loop_start') as self.mock_loop_start:
                    SUT = self.class_under_test(mock.Mock(), mock.Mock(), config_dict)
        SUT.client = mock.Mock()
        return SUT

    def test_connect(self):
        SUT = self.get_sut()

        self.mock_connect_async.assert_called_once()
        self.mock_loop_start.assert_called_once_with()
        self.assertFalse(SUT.connected)

    def test_on_connect_fail(self):
        SUT = self.get_sut()
        try:
            raise OSError('the reason')
        except OSError:
            SUT.on_connect_fail(None, None)

        self.assertIn('the reason', SUT.logger.logerr.call_args.args[0])

    def test_publish_not_accepted(self):
        for (rc, qos, is_error, unconfirmed) in ((paho.mqtt.client.MQTT_ERR_SUCCESS, 0, False, 0),
                                                 (paho.mqtt.client.MQTT_ERR_SUCCESS, 1, False, 1),
                                                 (paho.mqtt.client.MQTT_ERR_NO_CONN, 0, True, 0),
                                                 (paho.mqtt.client.MQTT_ERR_NO_CONN, 1, False, 1),
                                                 (paho.mqtt.client.MQTT_ERR_QUEUE_SIZE, 1, True, 0)):
            SUT = self.get_sut()
            SUT.client.publish.return_value.rc = rc
            SUT.publish_message(0, qos, False, 'topic', 'data')
            self.assertEqual(SUT.logger.logerr.called, is_error)
            self.assertEqual(len(SUT.unconfirmed), unconfirmed)

    def test_stop(self):
        for (published, is_error) in (([False, False, True], False), ([False] * 100, True)):
            SUT = self.get_sut(lwt={'topic': 'status', 'qos': 1})
            SUT.connected = True
            SUT.client.publish.return_value.rc = paho.mqtt.client.MQTT_ERR_SUCCESS
            SUT.client.publish.return_value.is_published.side_effect = published
            SUT.stop()

            SUT.client.publish.assert_called_once_with('status', 'offline', qos=1, retain=True)
            self.assertEqual(SUT.logger.logerr.called, is_error)
            SUT.client.disconnect.assert_called_once_with()
            SUT.client.loop_stop.assert_called_once_with()

    def test_stop_when_not_connected(self):
        SUT = self.get_sut(lwt={'topic': 'status'})
        SUT.stop()

        SUT.client.publish.assert_not_called()
        SUT.client.loop_stop.assert_called_once_with()

    def test_will_set_with_defaults(self):
        mock_logger = mock.Mock()
        mock_publisher = mock.Mock()

        config_dict = {
            'protocol': getattr(paho.mqtt.client, self.protocol_string, 0),
            'clientid': helpers.random_string(),
            'log_mqtt': random.choice([True, False]),
            'username': helpers.random_string(),
            'password': helpers.random_string(),
            'host': helpers.random_string(),
            'port': random.randint(1, 65535),
            'keepalive': random.randint(1, 30),
            'lwt': {
                'enable': True,
            }
        }
        config = configobj.ConfigObj(config_dict)

        with mock.patch('user.MQTTPublishV2.time'):
            with mqttstubs.patch(user.MQTTPublishV2.mqtt, "Client", mqttstubs.ClientStub):
                with mock.patch.object(user.MQTTPublishV2.AbstractPublisher, '_connect'):
                    with mock.patch.object(user.MQTTPublishV2.mqtt.Client, 'will_set') as mock_will_set:

                        self.class_under_test(mock_logger, mock_publisher, config)

                        mock_will_set.assert_called_once_with(topic='status', payload='offline', qos=0, retain=True)

    def test_will_set_with_configured_values(self):
        mock_logger = mock.Mock()
        mock_publisher = mock.Mock()

        config_dict = {
            'protocol': getattr(paho.mqtt.client, self.protocol_string, 0),
            'clientid': helpers.random_string(),
            'log_mqtt': random.choice([True, False]),
            'username': helpers.random_string(),
            'password': helpers.random_string(),
            'host': helpers.random_string(),
            'port': random.randint(1, 65535),
            'keepalive': random.randint(1, 30),
            'lwt': {
                'enable': True,
                'topic': helpers.random_string(),
                'offline_payload': helpers.random_string(),
                'qos': random.randint(1, 5),
                'retain': False,
            }
        }
        config = configobj.ConfigObj(config_dict)

        with mock.patch('user.MQTTPublishV2.time'):
            with mqttstubs.patch(user.MQTTPublishV2.mqtt, "Client", mqttstubs.ClientStub):
                with mock.patch.object(user.MQTTPublishV2.AbstractPublisher, '_connect'):
                    with mock.patch.object(user.MQTTPublishV2.mqtt.Client, 'will_set') as mock_will_set:

                        self.class_under_test(mock_logger, mock_publisher, config)

                        mock_will_set.assert_called_once_with(topic=config_dict['lwt']['topic'],
                                                              payload=config_dict['lwt']['offline_payload'],
                                                              qos=config_dict['lwt']['qos'],
                                                              retain=config_dict['lwt']['retain'])

    def test_publish(self):
        mock_logger = mock.Mock()
        mock_publisher = mock.Mock()

        config_dict = {
            'protocol': getattr(paho.mqtt.client, self.protocol_string, 0),
            'clientid': helpers.random_string(),
            'log_mqtt': random.choice([True, False]),
            'username': helpers.random_string(),
            'password': helpers.random_string(),
            'host': helpers.random_string(),
            'port': random.randint(1, 65535),
            'keepalive': random.randint(1, 30),
        }
        config = configobj.ConfigObj(config_dict)

        with mock.patch('user.MQTTPublishV2.time'):
            with mqttstubs.patch(user.MQTTPublishV2.mqtt, "Client", mqttstubs.ClientStub):
                with mock.patch.object(user.MQTTPublishV2.AbstractPublisher, '_connect'):
                    with mock.patch.object(user.MQTTPublishV2.mqtt.Client, 'publish') as mock_publish:

                        SUT = self.class_under_test(mock_logger, mock_publisher, config)

                        time_stamp = random.randint(10, 10000)
                        qos = random.randint(0, 10)
                        retain = random.choice([True, False])
                        topic = helpers.random_string()
                        data = helpers.random_string()
                        SUT.publish_message(time_stamp, qos, retain, topic, data)

                        mock_publish.assert_called_once_with(topic, data, qos=qos, retain=retain)


class TLSBase(unittest.TestCase):
    class_under_test = object
    protocol_string = None

    def test_tls_configuration_good(self):
        mock_logger = mock.Mock()
        mock_publisher = mock.Mock()

        config_dict = {
            'protocol': getattr(paho.mqtt.client, self.protocol_string, 0),
            'clientid': helpers.random_string(),
            'log_mqtt': random.choice([True, False]),
            'username': helpers.random_string(),
            'password': helpers.random_string(),
            'host': helpers.random_string(),
            'port': random.randint(1, 65535),
            'keepalive': random.randint(1, 30),
            'tls': {
                'enable': True,
                'ca_certs': helpers.random_string()

            }
        }
        config = configobj.ConfigObj(config_dict)

        with mock.patch('user.MQTTPublishV2.time'):
            with mqttstubs.patch(user.MQTTPublishV2.mqtt, "Client", mqttstubs.ClientStub):
                with mock.patch.object(user.MQTTPublishV2.AbstractPublisher, '_connect'):
                    with mock.patch.object(user.MQTTPublishV2.mqtt.Client, 'tls_set') as mock_tls_set:

                        self.class_under_test(mock_logger, mock_publisher, config)
                        mock_tls_set.assert_called_once_with(ca_certs=config_dict['tls']['ca_certs'],
                                                             certfile=None,
                                                             keyfile=None,
                                                             cert_reqs=ssl.CERT_REQUIRED,
                                                             tls_version=ssl.PROTOCOL_TLS,
                                                             ciphers=None)

    def test_missing_PROTOCOL_TLS(self):
        mock_logger = mock.Mock()
        mock_publisher = mock.Mock()

        tls_version = 'tls'
        config_dict = {
            'protocol': getattr(paho.mqtt.client, self.protocol_string, 0),
            'clientid': helpers.random_string(),
            'log_mqtt': random.choice([True, False]),
            'username': helpers.random_string(),
            'password': helpers.random_string(),
            'host': helpers.random_string(),
            'port': random.randint(1, 65535),
            'keepalive': random.randint(1, 30),
            'tls': {
                'enable': True,
                'ca_certs': helpers.random_string(),
                'tls_version': tls_version,
            }
        }
        config = configobj.ConfigObj(config_dict)

        with mock.patch('user.MQTTPublishV2.time'):
            with mqttstubs.patch(user.MQTTPublishV2.mqtt, "Client", mqttstubs.ClientStub):
                with mock.patch.object(user.MQTTPublishV2.AbstractPublisher, '_connect'):
                    with mock.patch.object(user.MQTTPublishV2.mqtt.Client, 'tls_set'):
                        try:
                            saved_version = ssl.PROTOCOL_TLS
                            del ssl.PROTOCOL_TLS
                        except AttributeError:
                            saved_version = None
                        with self.assertRaises(ValueError) as error:
                            self.class_under_test(mock_logger, mock_publisher, config)
                        if saved_version:
                            ssl.PROTOCOL_TLS = saved_version
                        self.assertEqual(error.exception.args[0], f"Invalid 'tls_version'., {tls_version}")

    def test_missing_PROTOCOL_TLSv1(self):
        mock_logger = mock.Mock()
        mock_publisher = mock.Mock()

        tls_version = 'tlsv1'
        config_dict = {
            'protocol': getattr(paho.mqtt.client, self.protocol_string, 0),
            'clientid': helpers.random_string(),
            'log_mqtt': random.choice([True, False]),
            'username': helpers.random_string(),
            'password': helpers.random_string(),
            'host': helpers.random_string(),
            'port': random.randint(1, 65535),
            'keepalive': random.randint(1, 30),
            'tls': {
                'enable': True,
                'ca_certs': helpers.random_string(),
                'tls_version': tls_version,
            }
        }
        config = configobj.ConfigObj(config_dict)

        with mock.patch('user.MQTTPublishV2.time'):
            with mqttstubs.patch(user.MQTTPublishV2.mqtt, "Client", mqttstubs.ClientStub):
                with mock.patch.object(user.MQTTPublishV2.AbstractPublisher, '_connect'):
                    with mock.patch.object(user.MQTTPublishV2.mqtt.Client, 'tls_set'):
                        try:
                            saved_version = ssl.PROTOCOL_TLSv1
                            del ssl.PROTOCOL_TLSv1
                        except AttributeError:
                            saved_version = None
                        with self.assertRaises(ValueError) as error:
                            self.class_under_test(mock_logger, mock_publisher, config)
                        if saved_version:
                            ssl.PROTOCOL_TLSv1 = saved_version
                        self.assertEqual(error.exception.args[0], f"Invalid 'tls_version'., {tls_version}")

    def test_missing_PROTOCOL_TLSv1_1(self):
        mock_logger = mock.Mock()
        mock_publisher = mock.Mock()

        tls_version = 'tlsv1_1'
        config_dict = {
            'protocol': getattr(paho.mqtt.client, self.protocol_string, 0),
            'clientid': helpers.random_string(),
            'log_mqtt': random.choice([True, False]),
            'username': helpers.random_string(),
            'password': helpers.random_string(),
            'host': helpers.random_string(),
            'port': random.randint(1, 65535),
            'keepalive': random.randint(1, 30),
            'tls': {
                'enable': True,
                'ca_certs': helpers.random_string(),
                'tls_version': tls_version,
            }
        }
        config = configobj.ConfigObj(config_dict)

        with mock.patch('user.MQTTPublishV2.time'):
            with mqttstubs.patch(user.MQTTPublishV2.mqtt, "Client", mqttstubs.ClientStub):
                with mock.patch.object(user.MQTTPublishV2.AbstractPublisher, '_connect'):
                    with mock.patch.object(user.MQTTPublishV2.mqtt.Client, 'tls_set'):
                        try:
                            saved_version = ssl.PROTOCOL_TLSv1_1
                            del ssl.PROTOCOL_TLSv1_1
                        except AttributeError:
                            saved_version = None
                        with self.assertRaises(ValueError) as error:
                            self.class_under_test(mock_logger, mock_publisher, config)
                        if saved_version:
                            ssl.PROTOCOL_TLSv1_1 = saved_version
                        self.assertEqual(error.exception.args[0], f"Invalid 'tls_version'., {tls_version}")

    def test_missing_PROTOCOL_TLSv1_2(self):
        mock_logger = mock.Mock()
        mock_publisher = mock.Mock()

        tls_version = 'tlsv1_2'
        config_dict = {
            'protocol': getattr(paho.mqtt.client, self.protocol_string, 0),
            'clientid': helpers.random_string(),
            'log_mqtt': random.choice([True, False]),
            'username': helpers.random_string(),
            'password': helpers.random_string(),
            'host': helpers.random_string(),
            'port': random.randint(1, 65535),
            'keepalive': random.randint(1, 30),
            'tls': {
                'enable': True,
                'ca_certs': helpers.random_string(),
                'tls_version': tls_version,
            }
        }
        config = configobj.ConfigObj(config_dict)

        with mock.patch('user.MQTTPublishV2.time'):
            with mqttstubs.patch(user.MQTTPublishV2.mqtt, "Client", mqttstubs.ClientStub):
                with mock.patch.object(user.MQTTPublishV2.AbstractPublisher, '_connect'):
                    with mock.patch.object(user.MQTTPublishV2.mqtt.Client, 'tls_set'):
                        try:
                            saved_version = ssl.PROTOCOL_TLSv1_2
                            del ssl.PROTOCOL_TLSv1_2
                        except AttributeError:
                            saved_version = None
                        with self.assertRaises(ValueError) as error:
                            self.class_under_test(mock_logger, mock_publisher, config)
                        if saved_version:
                            ssl.PROTOCOL_TLSv1_2 = saved_version
                        self.assertEqual(error.exception.args[0], f"Invalid 'tls_version'., {tls_version}")

    def test_missing_PROTOCOL_SSLv2(self):
        mock_logger = mock.Mock()
        mock_publisher = mock.Mock()

        tls_version = 'sslv2'
        config_dict = {
            'protocol': getattr(paho.mqtt.client, self.protocol_string, 0),
            'clientid': helpers.random_string(),
            'log_mqtt': random.choice([True, False]),
            'username': helpers.random_string(),
            'password': helpers.random_string(),
            'host': helpers.random_string(),
            'port': random.randint(1, 65535),
            'keepalive': random.randint(1, 30),
            'tls': {
                'enable': True,
                'ca_certs': helpers.random_string(),
                'tls_version': tls_version,
            }
        }
        config = configobj.ConfigObj(config_dict)

        with mock.patch('user.MQTTPublishV2.time'):
            with mqttstubs.patch(user.MQTTPublishV2.mqtt, "Client", mqttstubs.ClientStub):
                with mock.patch.object(user.MQTTPublishV2.AbstractPublisher, '_connect'):
                    with mock.patch.object(user.MQTTPublishV2.mqtt.Client, 'tls_set'):
                        try:
                            saved_version = ssl.PROTOCOL_SSLv2
                            del ssl.PROTOCOL_SSLv2
                        except AttributeError:
                            saved_version = None
                        with self.assertRaises(ValueError) as error:
                            self.class_under_test(mock_logger, mock_publisher, config)
                        if saved_version:
                            ssl.PROTOCOL_SSLv2 = saved_version
                        self.assertEqual(error.exception.args[0], f"Invalid 'tls_version'., {tls_version}")

    def test_missing_PROTOCOL_SSLv23(self):
        mock_logger = mock.Mock()
        mock_publisher = mock.Mock()

        tls_version = 'sslv23'
        config_dict = {
            'protocol': getattr(paho.mqtt.client, self.protocol_string, 0),
            'clientid': helpers.random_string(),
            'log_mqtt': random.choice([True, False]),
            'username': helpers.random_string(),
            'password': helpers.random_string(),
            'host': helpers.random_string(),
            'port': random.randint(1, 65535),
            'keepalive': random.randint(1, 30),
            'tls': {
                'enable': True,
                'ca_certs': helpers.random_string(),
                'tls_version': tls_version,
            }
        }
        config = configobj.ConfigObj(config_dict)

        with mock.patch('user.MQTTPublishV2.time'):
            with mqttstubs.patch(user.MQTTPublishV2.mqtt, "Client", mqttstubs.ClientStub):
                with mock.patch.object(user.MQTTPublishV2.AbstractPublisher, '_connect'):
                    with mock.patch.object(user.MQTTPublishV2.mqtt.Client, 'tls_set'):
                        try:
                            saved_version = ssl.PROTOCOL_SSLv23
                            del ssl.PROTOCOL_SSLv23
                        except AttributeError:
                            saved_version = None
                        with self.assertRaises(ValueError) as error:
                            self.class_under_test(mock_logger, mock_publisher, config)
                        if saved_version:
                            ssl.PROTOCOL_SSLv23 = saved_version
                        self.assertEqual(error.exception.args[0], f"Invalid 'tls_version'., {tls_version}")

    def test_missing_PROTOCOL_SSLv3(self):
        mock_logger = mock.Mock()
        mock_publisher = mock.Mock()

        tls_version = 'sslv3'
        config_dict = {
            'protocol': getattr(paho.mqtt.client, self.protocol_string, 0),
            'clientid': helpers.random_string(),
            'log_mqtt': random.choice([True, False]),
            'username': helpers.random_string(),
            'password': helpers.random_string(),
            'host': helpers.random_string(),
            'port': random.randint(1, 65535),
            'keepalive': random.randint(1, 30),
            'tls': {
                'enable': True,
                'ca_certs': helpers.random_string(),
                'tls_version': tls_version,
            }
        }
        config = configobj.ConfigObj(config_dict)

        with mock.patch('user.MQTTPublishV2.time'):
            with mqttstubs.patch(user.MQTTPublishV2.mqtt, "Client", mqttstubs.ClientStub):
                with mock.patch.object(user.MQTTPublishV2.AbstractPublisher, '_connect'):
                    with mock.patch.object(user.MQTTPublishV2.mqtt.Client, 'tls_set'):
                        try:
                            saved_version = ssl.PROTOCOL_SSLv3
                            del ssl.PROTOCOL_SSLv3
                        except AttributeError:
                            saved_version = None
                        with self.assertRaises(ValueError) as error:
                            self.class_under_test(mock_logger, mock_publisher, config)
                        if saved_version:
                            ssl.PROTOCOL_SSLv3 = saved_version
                        self.assertEqual(error.exception.args[0], f"Invalid 'tls_version'., {tls_version}")

    def test_invalid_certs_required(self):
        mock_logger = mock.Mock()
        mock_publisher = mock.Mock()

        certs_required = helpers.random_string()
        config_dict = {
            'protocol': getattr(paho.mqtt.client, self.protocol_string, 0),
            'clientid': helpers.random_string(),
            'log_mqtt': random.choice([True, False]),
            'username': helpers.random_string(),
            'password': helpers.random_string(),
            'host': helpers.random_string(),
            'port': random.randint(1, 65535),
            'keepalive': random.randint(1, 30),
            'tls': {
                'enable': True,
                'ca_certs': helpers.random_string(),
                'certs_required': certs_required
            }
        }
        config = configobj.ConfigObj(config_dict)

        with mock.patch('user.MQTTPublishV2.time'):
            with mqttstubs.patch(user.MQTTPublishV2.mqtt, "Client", mqttstubs.ClientStub):
                with mock.patch.object(user.MQTTPublishV2.AbstractPublisher, '_connect'):
                    with mock.patch.object(user.MQTTPublishV2.mqtt.Client, 'tls_set'):
                        try:
                            saved_version = ssl.PROTOCOL_SSLv3
                            del ssl.PROTOCOL_SSLv3
                        except AttributeError:
                            saved_version = None
                        with self.assertRaises(ValueError) as error:
                            self.class_under_test(mock_logger, mock_publisher, config)
                        if saved_version:
                            ssl.PROTOCOL_SSLv3 = saved_version
                        self.assertEqual(error.exception.args[0], f"Invalid 'certs_required'., {certs_required}")
