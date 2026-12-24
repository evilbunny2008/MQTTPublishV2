#    Copyright (c) 2025 Rich Bell <bellrichm@gmail.com>
#
#    See the file LICENSE.txt for your full rights.
#

"""
Publish to MQTT on loop or archive creation.
"""

import queue as Queue

import abc
import copy
import datetime
import json
import logging
import os
import random
import ssl
import sys
import threading
import time
import traceback

import configobj
import paho.mqtt.client as mqtt

import weecfg
import weeutil
import weewx

from weeutil.weeutil import to_bool, to_float, to_int
from weewx.engine import StdService

from user.MQTTPublishV2HA import HomeAssistant


# log = logging.getLogger(__name__)
def setup_logging(logging_level, config_dict):
    """ Setup logging for running in standalone mode."""
    if logging_level:
        weewx.debug = logging_level

    weeutil.logger.setup("wee_MQTTSS", config_dict)

class Logger:
    """ Manage the logging """
    def __init__(self):
        self.log = logging.getLogger(__name__)

    def logdbg(self, msg):
        """ log debug messages """
        self.log.debug("%s %s", threading.get_native_id(), msg)

    def loginf(self, msg):
        """ log informational messages """
        self.log.info("%s %s", threading.get_native_id(), msg)

    def logerr(self, msg):
        """ log error messages """
        self.log.error("%s %s", threading.get_native_id(), msg)

class AbstractPublisher(abc.ABC):
    """ Managing publishing to MQTT. """
    def __init__(self, logger, publisher, mqtt_config):
        self.logger = logger
        self.connected = False
        self.mqtt_logger = {
            mqtt.MQTT_LOG_INFO: self.logger.loginf,
            mqtt.MQTT_LOG_NOTICE: self.logger.loginf,
            mqtt.MQTT_LOG_WARNING: self.logger.loginf,
            mqtt.MQTT_LOG_ERR: self.logger.logerr,
            mqtt.MQTT_LOG_DEBUG: self.logger.logdbg
        }

        self.publisher = publisher
        self.mqtt_config = mqtt_config
        self.home_assistant = mqtt_config.get("home_assistant")

        # The QoS > 0 messages that the broker has not confirmed yet
        self.unconfirmed = []

        self.client = self.get_client(mqtt_config["clientid"], mqtt_config["protocol"])
        self.set_callbacks(mqtt_config["log_mqtt"])
        self.client.on_connect_fail = self.on_connect_fail
        if self.home_assistant is not None:
            self.client.on_message = self.home_assistant.on_message

        if mqtt_config["username"] is not None and mqtt_config["password"] is not None:
            self.client.username_pw_set(mqtt_config["username"], mqtt_config["password"])

        tls_dict = mqtt_config.get("tls")
        if tls_dict and to_bool(tls_dict.get("enable", True)):
            self._config_tls(tls_dict)

        self.lwt_dict = mqtt_config.get("lwt")
        if self.lwt_dict is not None and to_bool(self.lwt_dict.get("enable", True)):
            self.client.will_set(topic=self.lwt_dict.get("topic", "status"),
                                 payload=self.lwt_dict.get("offline_payload", "offline"),
                                 qos=to_int(self.lwt_dict.get("qos", 0)),
                                 retain=to_bool(self.lwt_dict.get("retain", True)))

        self._connect()

    @classmethod
    def get_publisher(cls, logger, publisher, mqtt_config):
        """ Factory method to get appropriate MQTTPublish for paho mqtt version. """
        if hasattr(mqtt, "CallbackAPIVersion"):
            protocol = mqtt_config["protocol"]
            if protocol in [mqtt.MQTTv31, mqtt.MQTTv311]:
                return PublisherV2MQTT3(logger, publisher, mqtt_config)

            return PublisherV2(logger, publisher, mqtt_config)

        return PublisherV1(logger, publisher, mqtt_config)

    def _connect(self):
        """ Start paho's network thread, it makes the first connection and all of the reconnections. """
        self.logger.loginf(f"Connecting to {self.mqtt_config['host']}:{self.mqtt_config['port']}.")
        self.client.reconnect_delay_set(min_delay=self.mqtt_config["min_delay"], max_delay=self.mqtt_config["max_delay"])
        self.connect_async(self.mqtt_config["host"], self.mqtt_config["port"], self.mqtt_config["keepalive"])
        self.client.loop_start()

    def stop(self):
        """ Disconnect from the broker, after giving it time to confirm the last messages. """
        if self.connected:
            # MQTT's LWT is sent from the broker on an unexpected disconnect.
            # So we need to send an offline message on an "expected" disconnect.
            if self.lwt_dict is not None and to_bool(self.lwt_dict.get("enable", True)):
                self.publish_message(0,
                                     to_int(self.lwt_dict.get("qos", 0)),
                                     to_bool(self.lwt_dict.get("retain", True)),
                                     self.lwt_dict.get("topic", "status"),
                                     self.lwt_dict.get("offline_payload", "offline"))
            self._wait_for_unconfirmed(self.mqtt_config["wait_for_inflight"])

        self.client.disconnect()
        self.client.loop_stop()

    def _wait_for_unconfirmed(self, timeout):
        """ Wait, up to timeout seconds in total, for the broker to confirm the outstanding messages. """
        deadline = time.monotonic() + timeout
        while self.connected and time.monotonic() < deadline:
            self._prune_unconfirmed()
            if not self.unconfirmed:
                return
            time.sleep(0.05)

        self._prune_unconfirmed()
        if self.unconfirmed:
            self.logger.logerr(f"Stopping with {len(self.unconfirmed)} messages not confirmed by the broker.")

    def _prune_unconfirmed(self):
        self.unconfirmed = [message for message in self.unconfirmed if not self._is_confirmed(message)]

    @staticmethod
    def _is_confirmed(message):
        try:
            return message.is_published()
        except (RuntimeError, ValueError):
            # paho was unable to send it, so there is nothing to wait for
            return True

    def on_connect_fail(self, _client, _userdata):
        """ The on_connect_fail callback, called when the broker cannot be reached. """
        # paho does not pass on the reason, but calls this while handling the exception
        self.logger.logerr(f"Unable to connect to {self.mqtt_config['host']}:{self.mqtt_config['port']}, "
                           f"will try again: {sys.exc_info()[1]}")

    def _config_tls(self, tls_dict):
        """ Configure TLS."""
        valid_cert_reqs = {
            "none": ssl.CERT_NONE,
            "optional": ssl.CERT_OPTIONAL,
            "required": ssl.CERT_REQUIRED
        }

        # Some versions are dependent on the OpenSSL install
        valid_tls_versions = {}
        try:
            valid_tls_versions["tls"] = ssl.PROTOCOL_TLS
        except AttributeError:
            pass
        try:
            valid_tls_versions["tlsv1"] = ssl.PROTOCOL_TLSv1
        except AttributeError:
            pass
        try:
            valid_tls_versions["tlsv11"] = ssl.PROTOCOL_TLSv1_1
        except AttributeError:
            pass
        try:
            valid_tls_versions["tlsv12"] = ssl.PROTOCOL_TLSv1_2
        except AttributeError:
            # Newer OpenSSL builds drop the legacy constant, but still support TLS 1.2
            valid_tls_versions["tlsv12"] = ssl.PROTOCOL_TLS_CLIENT
        try:
            valid_tls_versions["sslv2"] = ssl.PROTOCOL_SSLv2
        except AttributeError:
            pass
        try:
            valid_tls_versions["sslv23"] = ssl.PROTOCOL_SSLv23
        except AttributeError:
            pass
        try:
            valid_tls_versions["sslv3"] = ssl.PROTOCOL_SSLv3
        except AttributeError:
            pass

        ca_certs = tls_dict.get("ca_certs")
        if ca_certs == "":
            ca_certs = None

        certfile = tls_dict.get("certfile")
        if certfile and certfile.lower() == "none":
            certfile = None

        keyfile = tls_dict.get("keyfile")
        if keyfile and keyfile.lower() == "none":
            keyfile = None

        ciphers = tls_dict.get("ciphers")
        if ciphers and ciphers.lower() == "none":
            ciphers = None

        valid_cert_reqs = valid_cert_reqs.get(tls_dict.get("certs_required", "required"))
        if valid_cert_reqs is None:
            raise ValueError(f"Invalid 'certs_required'., {tls_dict['certs_required']}")

        if tls_dict.get("tls_version") == "tlsv13":
            self._config_tlsv13(ca_certs, certfile, keyfile, valid_cert_reqs, ciphers)
            return

        tls_version = valid_tls_versions.get(tls_dict.get("tls_version", "tls"))
        if tls_version is None:
            raise ValueError(f"Invalid 'tls_version'., {tls_dict['tls_version']}")

        self.client.tls_set(ca_certs=ca_certs,
                            certfile=certfile,
                            keyfile=keyfile,
                            cert_reqs=valid_cert_reqs,
                            tls_version=tls_version,
                            ciphers=ciphers)

    def _config_tlsv13(self, ca_certs, certfile, keyfile, cert_reqs, ciphers):
        """ Require TLS 1.3. Python has no protocol constant for it, so a minimum version is needed instead. """
        if not ssl.HAS_TLSv1_3:
            raise ValueError("Invalid 'tls_version'., tlsv13 is not supported by this OpenSSL install.")

        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.minimum_version = ssl.TLSVersion.TLSv1_3
        # Has to be turned off before the certificate requirements can be
        context.check_hostname = cert_reqs != ssl.CERT_NONE
        context.verify_mode = cert_reqs

        if ca_certs is not None:
            context.load_verify_locations(ca_certs)
        else:
            context.load_default_certs()
        if certfile is not None:
            context.load_cert_chain(certfile, keyfile)
        if ciphers is not None:
            context.set_ciphers(ciphers)

        self.client.tls_set_context(context)

    def publish_message(self, time_stamp, qos, retain, topic, data):
        """ Publish the message. """
        message = self.client.publish(topic, data, qos=qos, retain=retain)
        #self.logger.logdbg(f"At {int(time.time())} publishing: {int(time_stamp)} {message.mid} {qos} {topic}")

        # When the connection was just lost, paho keeps the QoS > 0 messages and sends them after reconnecting
        if message.rc != mqtt.MQTT_ERR_SUCCESS and not (message.rc == mqtt.MQTT_ERR_NO_CONN and qos > 0):
            self.logger.logerr(f"Unable to publish to {topic}: {mqtt.error_string(message.rc)}")
        elif qos > 0:
            self._prune_unconfirmed()
            self.unconfirmed.append(message)

    def get_client(self, client_id, protocol):
        """ Get the MQTT client. """
        raise NotImplementedError("Method 'get_client' is not implemented")

    def set_callbacks(self, log_mqtt):
        """ Setup the MQTT callbacks. """
        raise NotImplementedError("Method 'set_callbacks' is not implemented")

    def connect_async(self, host, port, keepalive):
        """ Set the MQTT server that the network thread connects to. """
        raise NotImplementedError("Method 'connect_async' is not implemented")

    def on_log(self, client, userdata, level, msg):
        """ The on_log callback. """
        raise NotImplementedError("Method 'on_log' is not implemented")

    def on_connect(self, client, userdata, flags, reason_code, properties):
        """ The on_connect callback.
            The signature differs between V1 and V2 of paho.mqtt, with more added in V2.
            So, in V1 the additional paramters are made as 'optional'."""
        raise NotImplementedError("Method 'on_connect' is not implemented")

    def on_disconnect(self, client, userdata, flags_rc, reason_code, properties):
        """ The on_disconnect callback.
            The signature differs between V1 and V2 of paho.mqtt, with more added in V2.
            So, in V1 the additional paramters are made as 'optional'."""
        raise NotImplementedError("Method 'on_disconnect' is not implemented")

    def on_publish(self, client, userdata, mid, reason_codes, properties):
        """ The on_publish callback.
            The signature differs between V1 and V2 of paho.mqtt, with more added in V2.
            So, in V1 the additional paramters are made as 'optional'."""
        raise NotImplementedError("Method 'on_publish' is not implemented")

class PublisherV1(AbstractPublisher):
    """ MQTTPublish that communicates with paho mqtt v1."""
    def __init__(self, logger, publisher, mqtt_config):
        protocol = mqtt_config["protocol"]
        if protocol not in [mqtt.MQTTv31, mqtt.MQTTv311]:
            raise ValueError(f"Invalid protocol, {protocol}.")

        super().__init__(logger, publisher, mqtt_config)

    def get_client(self, client_id, protocol):
        return mqtt.Client(  # depends on version of paho.mqtt pylint: disable=no-value-for-parameter
            client_id=client_id,
            protocol=protocol)

    def set_callbacks(self, log_mqtt):
        if log_mqtt:
            self.client.on_log = self.on_log

        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.client.on_publish = self.on_publish

    def connect_async(self, host, port, keepalive):
        self.client.connect_async(host, port, keepalive)

    def on_log(self, _client, _userdata, level, msg):
        self.mqtt_logger[level](f"MQTT log: {msg}")

    def on_connect(self, client, _userdata, flags, reason_code, properties=None):
        # https://pypi.org/project/paho-mqtt/#on-connect
        # reason_code:
        # 0: Connection successful
        # 1: Connection refused - incorrect protocol version
        # 2: Connection refused - invalid client identifier
        # 3: Connection refused - server unavailable
        # 4: Connection refused - bad username or password
        # 5: Connection refused - not authorised
        # 6-255: Currently unused.
        if int(reason_code) != 0:
            self.logger.logerr(f"Connection refused with result code {int(reason_code)}, {mqtt.connack_string(reason_code)}")
            return

        self.logger.loginf(f"Connected with result code {int(reason_code)}, {mqtt.error_string(reason_code)}")
        self.logger.loginf(f"Connected flags {str(flags)}")
        if self.lwt_dict is not None and to_bool(self.lwt_dict.get("enable", True)):
            self.client.publish(topic=self.lwt_dict.get("topic", "status"),
                                payload=self.lwt_dict.get("online_payload", "online"),
                                qos=to_int(self.lwt_dict.get("qos", 0)),
                                retain=to_bool(self.lwt_dict.get("retain", True)))
        if self.home_assistant is not None:
            self.home_assistant.on_connect(client)
        self.connected = True

    def on_disconnect(self, _client, _userdata, flags_rc, reason_code=None, properties=None):
        # https://pypi.org/project/paho-mqtt/#on-discconnect
        # The rc parameter indicates the disconnection state.
        # If MQTT_ERR_SUCCESS (0), the callback was called in response to a disconnect() call.
        # If any other value the disconnection was unexpected,
        # such as might be caused by a network error.
        rc = flags_rc
        if rc == 0:
            self.logger.loginf(f"Disconnected with result code {int(rc)}, {mqtt.error_string(rc)}")
        else:
            self.logger.logerr(f"Disconnected with result code {int(rc)}, {mqtt.error_string(rc)}")

        # paho's network thread takes care of reconnecting
        self.connected = False

    def on_publish(self, _client, _userdata, mid, reason_codes=None, properties=None):
        time_stamp = "          "
        qos = ""
        #self.logger.logdbg(f"At {int(time.time())} published: {time_stamp} {mid} {qos}")

class PublisherV2(AbstractPublisher):
    """ MQTTPublish that communicates with paho mqtt v2. """
    def get_client(self, client_id, protocol):
        return mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
                           protocol=protocol,
                           client_id=client_id)

    def set_callbacks(self, log_mqtt):
        if log_mqtt:
            self.client.on_log = self.on_log

        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.client.on_publish = self.on_publish

    def connect_async(self, host, port, keepalive):
        self.client.connect_async(host=host, port=port, keepalive=keepalive, clean_start=True)

    def on_log(self, _client, _userdata, level, msg):
        self.mqtt_logger[level](f"MQTT log: {msg}")

    def on_connect(self, client, _userdata, flags, reason_code, _properties):
        if int(reason_code.value) != 0:
            self.logger.logerr(f"Connection refused with result code {int(reason_code.value)}, {reason_code}")
            return

        self.logger.loginf(f"Connected with result code {int(int(reason_code.value))}")
        self.logger.loginf(f"Connected flags {str(flags)}")
        if self.lwt_dict is not None and to_bool(self.lwt_dict.get("enable", True)):
            self.client.publish(topic=self.lwt_dict.get("topic", "status"),
                                payload=self.lwt_dict.get("online_payload", "online"),
                                qos=to_int(self.lwt_dict.get("qos", 0)),
                                retain=to_bool(self.lwt_dict.get("retain", True)))
        if self.home_assistant is not None:
            self.home_assistant.on_connect(client)
        self.connected = True

    def on_disconnect(self, _client, _userdata, _flags, reason_code, _properties):
        # https://pypi.org/project/paho-mqtt/#on-discconnect
        # The rc parameter indicates the disconnection state.
        # If MQTT_ERR_SUCCESS (0), the callback was called in response to a disconnect() call.
        # If any other value the disconnection was unexpected,
        # such as might be caused by a network error.
        if int(reason_code.value) == 0:
            self.logger.loginf(f"Disconnected with result code {int(int(reason_code.value))}")
        else:
            self.logger.logerr(f"Disconnected with result code {int(int(reason_code.value))}")

        # paho's network thread takes care of reconnecting
        self.connected = False

    def on_publish(self, _client, _userdata, mid, _reason_codes, _properties):
        time_stamp = "          "
        qos = ""
        #self.logger.logdbg(f"At {int(time.time())} published: {time_stamp} {mid} {qos}")

class PublisherV2MQTT3(PublisherV2):
    """ MQTTPublish that communicates with paho mqtt v2. """
    def get_client(self, client_id, protocol):
        return mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
                           protocol=protocol,
                           client_id=client_id,
                           userdata=None,
                           clean_session=True)

    def connect_async(self, host, port, keepalive):
        self.client.connect_async(host=host, port=port, keepalive=keepalive)

class PublishWeeWX():
    """ Backwards compatibility class."""
    def __init__(self, engine, config_dict):
        self.mqtt_publish = MQTTPublish(engine, config_dict)

    def shutDown(self):  # Needed for backward compatibility pylint: disable=invalid-name
        """Run when an engine shutdown is requested."""
        self.mqtt_publish.shutDown()

class MQTTPublish(StdService):
    """ A service to publish WeeWX loop and/or archive data to MQTT. """
    def __init__(self, engine, config_dict):
        super().__init__(engine, config_dict)
        self.logger = Logger()

        self.version = "1.0.0"

        self.process_config_dict(config_dict)

        self.logger.loginf(f"MQTTPublish version: {self.version}.")

        service_dict = config_dict.get("MQTTPublishV2", {})

        exclude_keys = ["password"]
        sanitized_service_dict = {k: service_dict[k] for k in set(list(service_dict.keys())) - set(exclude_keys)}
        #self.logger.logdbg(f"sanitized configuration removed {exclude_keys}")
        #self.logger.logdbg(f"sanitized_service_dict is {sanitized_service_dict}")

        #  backwards compatability
        if "PublishWeeWX" in service_dict.sections:
            self.logger.logerr("'PublishWeeWX' is deprecated. Move options to top level, '[MQTTPublishV2]'.")
            service_dict = config_dict.get("MQTTPublishV2", {}).get("PublishWeeWX", {})

        self.enable = to_bool(service_dict.get("enable", True))
        if not self.enable:
            self.logger.loginf("Not enabled, exiting.")
            return

        data_binding = service_dict.get("data_binding", "wx_binding")
        self.manager_dict = weewx.manager.get_manager_dict_from_config(config_dict, data_binding)

        self.topics_loop, self.topics_archive = self.configure_topics(service_dict)
        self.logger.logdbg(f"archive topic configuration is: {self.topics_archive}")
        self.logger.logdbg(f"loop topic configuration is: {self.topics_loop}")

        self.mqtt_config = {}
        self.mqtt_config["keepalive"] = to_int(service_dict.get("keepalive", 60))

        self.mqtt_config["min_delay"] = to_int(service_dict.get("min_delay", 1))
        self.mqtt_config["max_delay"] = to_int(service_dict.get("max_delay", 60))
        self.mqtt_config["wait_for_inflight"] = to_float(service_dict.get("wait_for_inflight", 2))
        for option in ("max_retries", "wait_between_retries"):
            if option in service_dict:
                self.logger.loginf(f"'{option}' is no longer used, see 'min_delay' and 'max_delay'.")
        self.mqtt_config["log_mqtt"] = to_bool(service_dict.get("log_mqtt", service_dict.get("mqtt_log", False)))
        self.mqtt_config["host"] = service_dict.get("host", "localhost")
        self.mqtt_config["port"] = to_int(service_dict.get("port", 1883))
        self.mqtt_config["username"] = service_dict.get("username") or None
        self.mqtt_config["password"] = service_dict.get("password") or None
        self.mqtt_config["clientid"] = service_dict.get("clientid", "MQTTPublish-" + str(random.randint(1000, 9999)))

        protocol_string = service_dict.get("protocol", "MQTTv311")
        self.mqtt_config["protocol"] = getattr(mqtt, protocol_string, 0)

        self.mqtt_config["tls"] = service_dict.get("tls")
        self.mqtt_config["lwt"] = service_dict.get("lwt")

        sanitized_mqtt_config = {k: self.mqtt_config[k] for k in set(list(self.mqtt_config.keys())) - set(exclude_keys)}
        self.logger.logdbg(f"sanitized mqtt_config removed {exclude_keys}")
        self.logger.logdbg(f"sanitized_mqtt_config is {sanitized_mqtt_config}")

        ha_dict = service_dict.get("home_assistant")
        if ha_dict is not None and to_bool(ha_dict.get("enable", True)):
            self.mqtt_config["home_assistant"] = HomeAssistant(self.logger,
                                                               ha_dict,
                                                               self.mqtt_config["lwt"],
                                                               [self.topics_loop, self.topics_archive],
                                                               HomeAssistant.get_labels(config_dict))

        self.max_thread_restarts = to_int(service_dict.get("max_thread_restarts", 2))
        # ToDo: change this so it gets reset to zero when the thread is fully up and running (connected) - not as easy as it sounds
        self.thread_restarts = 0

        # ToDo: tie this into the topic bindings somehow...
        # But note, this is also the default setting for topics
        binding = weeutil.weeutil.option_as_list(service_dict.get("binding", ["archive", "loop"]))

        self.data_queue = Queue.Queue()

        if "loop" in binding:
            self.bind(weewx.NEW_LOOP_PACKET, self.new_loop_packet)

        if "archive" in binding:
            self.bind(weewx.NEW_ARCHIVE_RECORD, self.new_archive_record)

        self._thread = PublishWeeWXThread(self.logger,
                                          (self.manager_dict,
                                          self.mqtt_config),
                                          (self.topics_loop,
                                          self.topics_archive),
                                          self.data_queue)
        self.thread_start()


    def process_config_dict(self, config_dict):

        try:
            root_dict = weeutil.startup.extract_roots(config_dict)
            if root_dict is not None:
                ext_dir = root_dict.get("EXT_DIR", None)
                if ext_dir is not None:
                    ext_cache_dir = os.path.join(ext_dir, "MQTTPublishV2")
                    _, installer = weecfg.get_extension_installer(ext_cache_dir)
                    self.version = installer.get("version", "1.0.0")

        except Exception as e:
            self.logger.logerr(f"Error! Unable to get extension version, e: {str(e)}")


    def configure_fields(self,
                         fields_dict,
                         ignore,
                         publish_none_value,
                         append_unit_label,
                         conversion_type,
                         format_string,
                         day=False,
                         yesterday=False,
                         month=False,
                         last_month=False,
                         year=False,
                         last_year=False,
                         alltime=False,
                         minmax=None,
                         round_to=None,
                         suppression_threshold=0):

        """ Configure the fields. """
        fields = {}
        archive_fields = {}
        topic_periods = {
            "day": day,
            "yesterday": yesterday,
            "month": month,
            "last_month": last_month,
            "year": year,
            "last_year": last_year,
            "alltime": alltime,
        }
        if fields_dict:
            for field in fields_dict.sections:
                fields[field] = {}
                field_dict = fields_dict.get(field, {})

                group = field_dict.get("group", None)
                if group is not None and weewx.units.obs_group_dict.get(field) is None:
                    self.logger.loginf(f"Added {field} to {group}")
                    weewx.units.obs_group_dict[field] = group

                fields[field]["name"] = field_dict.get("name", field)
                fields[field]["unit"] = field_dict.get("unit", None)
                fields[field]["group"] = group
                fields[field]["ignore"] = to_bool(field_dict.get("ignore", ignore))
                fields[field]["publish_none_value"] = to_bool(field_dict.get("publish_none_value", publish_none_value))
                fields[field]["append_unit_label"] = to_bool(field_dict.get("append_unit_label", append_unit_label))
                fields[field]["conversion_type"] = field_dict.get("conversion_type", conversion_type)
                fields[field]["format_string"] = field_dict.get("format_string", format_string)
                fields[field]["round"] = to_int(field_dict.get("round", round_to))
                fields[field]["suppression_threshold"] = to_float(field_dict.get("suppression_threshold",
                                                                                 suppression_threshold))

                tmp_minmax = field_dict.get("minmax", minmax)

                # Each field starts from the topic's settings, not those of the previous field
                periods = {period: to_bool(field_dict.get(period, default))
                           for period, default in topic_periods.items()}

                for period, is_active in periods.items():

                    new_field = field
                    if is_active:
                        new_field = f"{period}_" + field

                    if not (tmp_minmax is None or any(periods.values())):
                        archive_fields[new_field] = copy.deepcopy(fields[field])

                    else:
                        if tmp_minmax is None and field != "wind":
                            archive_fields[new_field] = copy.deepcopy(fields[field])
                            archive_fields[new_field]["name"] = new_field

                        if tmp_minmax == "sum":
                            new_field1 = new_field + "_sum"
                            archive_fields[new_field1] = copy.deepcopy(fields[field])
                            archive_fields[new_field1]["name"] = new_field1

                        if tmp_minmax in ["min", "both"]:
                            new_field1 = new_field + "_min"
                            new_field2 = new_field + "_mintime"
                            archive_fields[new_field1] = copy.deepcopy(fields[field])
                            archive_fields[new_field1]["name"] = new_field1
                            archive_fields[new_field2] = copy.deepcopy(fields[field])
                            archive_fields[new_field2]["name"] = new_field2

                        if tmp_minmax in ["max", "both"]:
                            new_field1 = new_field + "_max"
                            new_field2 = new_field + "_maxtime"
                            archive_fields[new_field1] = copy.deepcopy(fields[field])
                            archive_fields[new_field1]["name"] = new_field1
                            archive_fields[new_field2] = copy.deepcopy(fields[field])
                            archive_fields[new_field2]["name"] = new_field2

                        if field == "wind":
                            for type in ["avg", "vecdir", "max", "maxtime", "gustdir"]:
                                new_field1 = new_field + "_" + type
                                archive_fields[new_field1] = copy.deepcopy(fields[field])
                                archive_fields[new_field1]["name"] = new_field1

                                if type in ["vecdir", "gustdir"]:
                                    new_field1 += "_str"
                                    archive_fields[new_field1] = copy.deepcopy(fields[field])
                                    archive_fields[new_field1]["name"] = new_field1

        # self.logger.logdbg(f"Configured fields: {fields}.")
        return fields, archive_fields

    def configure_topics(self, service_dict):
        """ Configure the topics. """
        # ToDo: cleanup 'topic_dic1' once tests are in place
        topic_dict1 = service_dict.get("topics", None)

        if topic_dict1 is None:
            raise ValueError("[[topics]] is required.")

        default_qos = to_int(service_dict.get("qos", 0))
        default_retain = to_bool(service_dict.get("retain", False))
        default_type = service_dict.get("type", "json")
        default_binding = weeutil.weeutil.option_as_list(service_dict.get("binding", ["archive", "loop"]))

        default_append_label = service_dict.get("append_unit_label", True)
        default_conversion_type = service_dict.get("conversion_type", None)
        default_format_string = service_dict.get("format", "%s")

        topics_loop = {}
        topics_archive = {}
        for topic in topic_dict1.sections:
            topic_dict = topic_dict1.get(topic, {})
            publish = to_bool(topic_dict.get("publish", True))
            qos = to_int(topic_dict.get("qos", default_qos))
            retain = to_bool(topic_dict.get("retain", default_retain))
            data_type = topic_dict.get("type", default_type)
            binding = weeutil.weeutil.option_as_list(topic_dict.get("binding", default_binding))
            unit_system_name = topic_dict.get("unit_system", service_dict.get("unit_system", "US"))
            unit_system = weewx.units.unit_constants[unit_system_name]

            ignore = to_bool(topic_dict.get("ignore", False))
            publish_none_value = to_bool(topic_dict.get("publish_none_value", False))
            append_unit_label = to_bool(topic_dict.get("append_unit_label", default_append_label))
            conversion_type = topic_dict.get("conversion_type", default_conversion_type)
            format_string = topic_dict.get("format", default_format_string)

            round_to = topic_dict.get("round", service_dict.get("round", None))
            suppression_threshold = topic_dict.get("suppression_threshold", service_dict.get("suppression_threshold", 0))
            minimum_interval = to_float(topic_dict.get("minimum_interval", service_dict.get("minimum_interval", 0)))
            if minimum_interval and retain and data_type != "individual":
                self.logger.logerr(f"Topic, {topic}, has both 'minimum_interval' and 'retain' set, "
                                   "so the retained message will not always have all of the fields.")

            day = to_bool(topic_dict.get("day", False))
            yesterday = to_bool(topic_dict.get("yesterday", False))
            month = to_bool(topic_dict.get("month", False))
            last_month = to_bool(topic_dict.get("last_month", False))
            year = to_bool(topic_dict.get("year", False))
            last_year = to_bool(topic_dict.get("last_year", False))
            alltime = to_bool(topic_dict.get("alltime", False))

            minmax = topic_dict.get("minmax", None)

            if minmax not in ["min", "max", "sum", "both"]:
                minmax = None

            fields_dict = topic_dict.get("fields", None)
            loop_fields, archive_fields = {}, {}
            if fields_dict is None:
                self.logger.logerr(f"Topic, {topic}, has no [[[[fields]]]] section, so it has no data to publish.")
            else:
                loop_fields, archive_fields = self.configure_fields(fields_dict,
                                               ignore,
                                               publish_none_value,
                                               append_unit_label,
                                               conversion_type,
                                               format_string,
                                               day,
                                               yesterday,
                                               month,
                                               last_month,
                                               year,
                                               last_year,
                                               alltime,
                                               minmax,
                                               round_to,
                                               suppression_threshold)

            if "loop" in binding:
                if not publish:
                    continue
                topics_loop[topic] = {}
                topics_loop[topic]["qos"] = qos
                topics_loop[topic]["retain"] = retain
                topics_loop[topic]["type"] = data_type
                topics_loop[topic]["unit_system"] = unit_system
                topics_loop[topic]["guarantee_delivery"] = to_bool(topic_dict.get("guarantee_delivery", False))
                if topics_loop[topic]["guarantee_delivery"] and topics_loop[topic]["qos"] == 0:
                    raise ValueError("QOS must be greater than 0 to guarantee delivery.")
                topics_loop[topic]["ignore"] = ignore
                topics_loop[topic]["append_unit_label"] = append_unit_label
                topics_loop[topic]["conversion_type"] = conversion_type
                topics_loop[topic]["format"] = format_string
                topics_loop[topic]["minimum_interval"] = minimum_interval
                topics_loop[topic]["fields"] = dict(loop_fields)

            if "archive" in binding:
                if not publish:
                    continue
                topics_archive[topic] = {}
                topics_archive[topic]["qos"] = qos
                topics_archive[topic]["retain"] = retain
                topics_archive[topic]["type"] = data_type
                topics_archive[topic]["unit_system"] = unit_system
                topics_archive[topic]["guarantee_delivery"] = to_bool(topic_dict.get("guarantee_delivery", False))
                if topics_archive[topic]["guarantee_delivery"] and topics_archive[topic]["qos"] == 0:
                    raise ValueError("QOS must be greater than 0 to guarantee delivery.")
                topics_archive[topic]["ignore"] = ignore
                topics_archive[topic]["append_unit_label"] = append_unit_label
                topics_archive[topic]["conversion_type"] = conversion_type
                topics_archive[topic]["format"] = format_string
                topics_archive[topic]["minimum_interval"] = minimum_interval
                topics_archive[topic]["fields"] = dict(archive_fields)

        #self.logger.logdbg(f"Loop topics: {topics_loop}")
        #self.logger.logdbg(f"Archive topics: {topics_archive}")
        return topics_loop, topics_archive

    def thread_start(self):
        """Start the publishing thread."""
        self.logger.loginf("Starting thread.")
        self._thread.start()
        # ToDo: configure how long to wait for thread to start
        self.thread_start_wait = 5.0
        self.logger.loginf("Joining thread.")
        # self._thread.join(self.thread_start_wait)
        self.logger.loginf("Joined thread.")

        if not self._thread.is_alive():
            raise weewx.WakeupError("Unable to start MQTT publishing thread.")

        self.logger.loginf("Thread started.")

    def new_loop_packet(self, event):
        """ Handle loop packets. """

        #self.logger.loginf(f"event.packet: {event.packet}")

        self._handle_record("loop", dict(event.packet))

    def new_archive_record(self, event):
        """ Handle archive records. """

        #self.logger.loginf(f"event.record: {event.record}")

        self._handle_record("archive", dict(event.record))

    # The records are copied, as other services can still change them while the publishing thread is using them
    def _handle_record(self, data_type, data):
        if not self._thread.is_alive():
            if self.thread_restarts < self.max_thread_restarts:
                self.thread_restarts += 1
                self._thread = \
                    PublishWeeWXThread(self.logger,
                                       (self.manager_dict,
                                       self.mqtt_config),
                                       (self.topics_loop,
                                       self.topics_archive),
                                       self.data_queue)
                self.thread_start()

                self.data_queue.put({"time_stamp": data["dateTime"], "type": data_type, "data": data})
                self._thread.threading_event.set()
            else:
                raise weewx.StopNow("MQTT publishing thread has stopped.")
        else:
            self.data_queue.put({"time_stamp": data["dateTime"], "type": data_type, "data": data})
            self._thread.threading_event.set()

    def shutDown(self):
        """Run when an engine shutdown is requested."""
        self.logger.loginf("Shutdown initiatead")
        if self._thread:
            self.logger.loginf("Shutdown of thread initiated")
            self._thread.running = False
            self._thread.threading_event.set()
            self._thread.join(20.0)
            if self._thread.is_alive():
                self.logger.logerr(f"Unable to shut down {self._thread.name} thread")

            self._thread = None

class PublishWeeWXThread(threading.Thread):
    """Publish WeeWX data to MQTT. """
    UNIT_REDUCTIONS = {
        "degree_F": "F",
        "degree_C": "C",
        "inch": "in",
        "mile_per_hour": "mph",
        "mile_per_hour2": "mph",
        "km_per_hour": "kph",
        "km_per_hour2": "kph",
        "knot": "knot",
        "knot2": "knot2",
        "meter_per_second": "mps",
        "meter_per_second2": "mps",
        "degree_compass": None,
        "watt_per_meter_squared": "Wpm2",
        "uv_index": None,
        "percent": None,
        "unix_epoch": None,
    }

    def __init__(self, logger, configs, topics, data_queue):
        threading.Thread.__init__(self)
        self.logger = logger

        self.logger.loginf("Initializing publishing thread.")

        manager_dict, mqtt_config = configs
        topics_loop, topics_archive = topics

        self.manager_dict = manager_dict
        self.publisher = None

        self.db_manager = None

        self.mqtt_config = mqtt_config
        self.topics_loop = topics_loop
        self.topics_archive = topics_archive
        self.home_assistant = mqtt_config.get("home_assistant")

        self.data_queue = data_queue
        self.threading_event = threading.Event()

        # The last value of each field of the topics that have a minimum_interval
        self.last_published = {}

        # ToDo: Rename? It doesn't truly signfy running - more that the thread exists
        self.running = True

    def update_record(self, topic_dict, record):
        """ Update the record. """
        final_record = {}
        updated_record = weewx.units.to_std_system(record, topic_dict["unit_system"])

        topics = topic_dict["fields"]

        #self.logger.loginf(f"topics.keys(): {topics.keys()}")

        for var in updated_record:

            #self.logger.loginf(f"row: {row}")

            for field in topics:

                field_dict = topics[field]

                if field_dict.get("name") != var:
                    continue

                #self.logger.loginf(f"field_dict: {field} -- {field_dict}")

                ignore = field_dict.get("ignore", topic_dict.get("ignore"))
                publish_none_value = field_dict.get("publish_none_value", topic_dict.get("publish_none_value"))

                if ignore:
                    self.logger.loginf(f"Ignoring {field}")
                    continue

                if updated_record[var] is None and not publish_none_value:
                    continue

                #self.logger.loginf(f"1 {field}: {updated_record[var]}")

                (name, value) = self.update_field(self.logger, topic_dict, field_dict, \
                                                  field, updated_record[var], updated_record["usUnits"])

                #self.logger.loginf(f"2 {name} == {value}")

                final_record[field] = value

        return final_record

    @staticmethod
    def update_field(logger, topic_dict, field_dict, field, value, unit_system):
        """ Update field. """
        name = field_dict.get("name", field)
        unit = field_dict.get("unit", None)

        append_unit_label = field_dict.get("append_unit_label", topic_dict.get("append_unit_label"))

        if append_unit_label:
            if unit is None:
                (unit_type, _) = weewx.units.getStandardUnitType(unit_system, name)
            else:
                unit_type = unit
            unit_type = PublishWeeWXThread.UNIT_REDUCTIONS.get(unit_type, unit_type)
            if unit_type is not None:
                name = f"{name}_{unit_type}"

        unit = field_dict.get("unit", None)
        if unit is not None:
            (from_unit, from_group) = weewx.units.getStandardUnitType(unit_system, field)
            from_tuple = (value, from_unit, from_group)
            converted_value = weewx.units.convert(from_tuple, unit)[0]
        else:
            converted_value = value

        #logger.loginf(f"value: {value}")
        #logger.loginf(f"converted_value: {converted_value}")

        round_to = field_dict.get("round")
        if round_to is not None and isinstance(converted_value, float):
            converted_value = round(converted_value, round_to)

        conversion_type = field_dict.get("conversion_type", topic_dict.get("conversion_type"))
        format_string = field_dict.get("format_string", topic_dict.get("format"))
        if conversion_type == "integer":
            if converted_value is not None:
                formatted_value = to_int(converted_value)
            else:
                formatted_value = 0
        elif conversion_type == "float":
            if converted_value is not None:
                formatted_value = to_float(converted_value)
            else:
                formatted_value = 0
        elif conversion_type == "ordinal_compass":
            if converted_value is not None:
                formatter = weewx.units.Formatter()
                formatted_value = formatter.to_ordinal_compass((converted_value,))
            else:
                formatted_value = "N/A"
        elif conversion_type is not None:
            if converted_value is not None:
                formatted_value = format_string % converted_value
            else:
                formatted_value = ""
        else:
            formatted_value = converted_value

        return name, formatted_value

    def _update_home_assistant(self, time_stamp, topic, topic_dict, record):
        """ Tell Home Assistant about any new fields, before their data is published. """
        if self.home_assistant is not None:
            self.home_assistant.update(self.publisher, time_stamp, topic, topic_dict, record)

    def _remove_unchanged(self, time_stamp, topic, topic_dict, record):
        """ Remove the fields that have not changed enough since they were last published.
            All of the fields are kept once every minimum_interval minutes. """
        interval = int(time_stamp // (topic_dict["minimum_interval"] * 60))
        last_published = self.last_published.setdefault(topic, {})

        changed_record = {}
        for field, value in record.items():
            (last_interval, last_value) = last_published.get(field, (None, None))
            threshold = topic_dict["fields"][field]["suppression_threshold"]
            if interval != last_interval or self._has_changed(value, last_value, threshold):
                changed_record[field] = value
                last_published[field] = (interval, value)

        return changed_record

    @staticmethod
    def _has_changed(value, last_value, threshold):
        try:
            return abs(float(value) - float(last_value)) > threshold
        except (TypeError, ValueError):
            # At least one of them is None or text
            return value != last_value

    def publish_row(self, time_stamp, data, topics):
        """ Publish the data. """
        for topic, topic_dict in topics.items():
            record = self.update_record(topic_dict, data)
            if topic_dict["type"] != "keyword":
                self._update_home_assistant(time_stamp, topic, topic_dict, record)

            if topic_dict.get("minimum_interval"):
                record = self._remove_unchanged(time_stamp, topic, topic_dict, record)
                if not record:
                    continue

            if topic_dict["type"] == "json":
                messages = {topic: json.dumps(record)}
            elif topic_dict["type"] == "keyword":
                messages = {topic: ", ".join(f"{key}={val}" for (key, val) in record.items())}
            elif topic_dict["type"] == "individual":
                messages = {f"{topic}/{key}": value for (key, value) in record.items()}
            else:
                messages = {}

            for message_topic, payload in messages.items():
                self.publisher.publish_message(time_stamp, topic_dict["qos"], topic_dict["retain"], message_topic, payload)

    def _wait(self, seconds):
        """ Wait for something to do, for up to the number of seconds. """
        self.threading_event.wait(seconds)
        self.threading_event.clear()

    def run(self):
        self.logger.loginf(f"Starting publishing loop {self.name}.")
        threading.current_thread().name = f"MQTTPublish-{threading.get_native_id()}"

        try:
            # need to instantiate inside thread
            self.publisher = AbstractPublisher.get_publisher(self.logger, self, self.mqtt_config)

            with weewx.manager.open_manager(self.manager_dict) as db_manager:
                self.db_manager = db_manager
                while self.running:
                    if not self.publisher.connected:
                        # Leave the data in the queue until it can be sent
                        self._wait(1)
                        continue

                    try:
                        data2 = self.data_queue.get_nowait()
                    except Queue.Empty:
                        self._wait(5)
                        continue

                    # self.logger.logdbg(f"pulled from the data_queue: {data2}")
                    if data2["type"] == "loop":
                        self.publish_row(data2["time_stamp"], data2["data"], self.topics_loop)
                    elif data2["type"] == "archive":
                        self.publish_row(data2["time_stamp"], data2["data"], self.topics_archive)
                    else:
                        self.logger.logerr(f"Unknown data type, {data2['type']}")
        finally:
            # Otherwise the network thread would stay connected when this thread fails
            if self.publisher is not None:
                self.publisher.stop()

        self.logger.loginf(f"Exited publishing loop {self.name}.")
