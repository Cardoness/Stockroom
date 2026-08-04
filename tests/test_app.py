import os
import tempfile
import unittest

from app import create_app, get_products


class StockroomTestCase(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(); os.close(fd)
        self.app = create_app({"TESTING": True, "DATABASE": self.path, "SECRET_KEY": "test"})
        result = self.app.test_cli_runner().invoke(args=["init-db"])
        self.assertEqual(result.exit_code, 0)
        self.client = self.app.test_client()

    def tearDown(self): os.unlink(self.path)

    def test_ledger_derives_quantity(self):
        self.client.post("/products", data={"sku":"TEST-1","name":"Test Item","reorder_level":"2","unit_cost":"10"})
        self.client.post("/products/1/adjust", data={"amount":"5","note":"Delivery"})
        with self.app.app_context(): self.assertEqual(get_products()[0]["quantity"], 5)

    def test_prevents_negative_stock(self):
        self.client.post("/products", data={"sku":"TEST-1","name":"Test Item","reorder_level":"2","unit_cost":"10"})
        response = self.client.post("/products/1/adjust", data={"amount":"-1"}, follow_redirects=True)
        self.assertIn(b"cannot make stock negative", response.data)


if __name__ == "__main__": unittest.main()
