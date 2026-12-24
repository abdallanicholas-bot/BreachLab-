from unittest import TestCase
from unittest.mock import patch
from fastapi import HTTPException
from breachlab.updates import check


class UpdateTest(TestCase):
    @patch("http.client.HTTPSConnection")
    def test_check(self,conn):
        reply=conn.return_value.getresponse.return_value
        reply.status=200
        reply.read.return_value=b'{"version":"0.10.0"}'
        self.assertTrue(check("0.3.0")["newer"])
        reply.status=301
        with self.assertRaises(HTTPException):
            check("0.3.0")
