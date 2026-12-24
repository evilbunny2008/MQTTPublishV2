#
#    See the file LICENSE.txt for your full rights.
#
# pylint: disable=missing-docstring, protected-access

import ssl
import unittest
from unittest import mock

import user.MQTTPublishV2


class TestTLSv13(unittest.TestCase):
    @staticmethod
    def get_context(**options):
        sut = user.MQTTPublishV2.PublisherV2.__new__(user.MQTTPublishV2.PublisherV2)
        sut.client = mock.Mock()
        sut._config_tls({"tls_version": "tlsv13", **options})
        sut.client.tls_set.assert_not_called()
        return sut.client.tls_set_context.call_args.args[0]

    def test_required(self):
        context = self.get_context()
        self.assertEqual(context.minimum_version, ssl.TLSVersion.TLSv1_3)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)

    def test_no_certificate_check(self):
        context = self.get_context(certs_required="none")
        self.assertEqual(context.verify_mode, ssl.CERT_NONE)
        self.assertFalse(context.check_hostname)

    def test_not_supported(self):
        with mock.patch("user.MQTTPublishV2.ssl.HAS_TLSv1_3", False):
            with self.assertRaises(ValueError):
                self.get_context()


if __name__ == "__main__":
    unittest.main(exit=False)
