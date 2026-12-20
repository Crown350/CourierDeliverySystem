import csv
import hashlib
import os
import tempfile
import unittest

from courier_coursework import (
    DeliveryRepository,
    Security,
    export_orders_to_csv,
    parse_price,
)


class TestCourierDeliverySystem(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "test_delivery.db")
        self.repo = DeliveryRepository(db_path=self.db_path)

    def tearDown(self):
        self.repo.close()
        self.tmpdir.cleanup()

    def test_seed_and_pbkdf2_authentication(self):
        admin = self.repo.authenticate("admin", "admin")
        self.assertIsNotNone(admin)
        self.assertEqual(admin[3], "dispatcher")
        self.assertTrue(admin[2].startswith("pbkdf2_sha256$"))

        courier = self.repo.authenticate("courier1", "123")
        self.assertIsNotNone(courier)
        self.assertEqual(courier[3], "courier")
        self.assertIsNone(self.repo.authenticate("admin", "wrong"))
        self.assertEqual(len(self.repo.get_orders()), 30)

    def test_legacy_sha256_hash_supported(self):
        legacy_hash = hashlib.sha256(b"legacy_pw").hexdigest()
        self.repo.cursor.execute(
            "INSERT INTO users (username, password, role, full_name, phone, location) "
            "VALUES (?, ?, 'courier', 'Legacy User', '+79001112233', 'Зона А')",
            ("legacy", legacy_hash),
        )
        self.repo.conn.commit()

        user = self.repo.authenticate("legacy", "legacy_pw")
        self.assertIsNotNone(user)
        self.assertEqual(user[1], "legacy")

    def test_order_lifecycle_no_double_payout_and_completed_at(self):
        self.assertTrue(
            self.repo.register_user(
                "c_test", "pw123", "courier", "Тест Курьер", "+79001234567"
            )
        )
        courier = self.repo.authenticate("c_test", "pw123")
        cid = courier[0]
        self.assertEqual(courier[7], 0.0)

        oid = self.repo.create_order(
            {
                "client": "ООО Тест",
                "address": "ул. Тестовая, 1",
                "phone": "+79990001122",
                "desc": "Пакет",
                "price": "1000,5",
                "zone": "Зона А",
                "priority": "Высокий",
            },
            "Admin",
        )

        # Atomic assign succeeds once, fails on second claim
        self.assertTrue(self.repo.assign_order(oid, cid, "Тест Курьер"))
        self.assertFalse(self.repo.assign_order(oid, cid, "Тест Курьер"))

        self.assertTrue(
            self.repo.update_order_status(oid, "В работе", "Тест Курьер", cid)
        )
        self.assertTrue(
            self.repo.update_order_status(oid, "Доставлен", "Тест Курьер", cid)
        )
        # Second delivery call must NOT double-credit courier balance
        self.assertTrue(
            self.repo.update_order_status(oid, "Доставлен", "Тест Курьер", cid)
        )

        updated_courier = self.repo.get_user_by_id(cid)
        self.assertAlmostEqual(updated_courier[7], round(1000.5 * 0.4, 2))

        completed_at = self.repo.cursor.execute(
            "SELECT completed_at FROM orders WHERE id=?", (oid,)
        ).fetchone()[0]
        self.assertIsNotNone(completed_at)

    def test_delete_courier_preserves_delivered_orders(self):
        self.assertTrue(
            self.repo.register_user(
                "c_fire", "pw123", "courier", "Увольняемый Курьер", "+79005556677"
            )
        )
        cid = self.repo.authenticate("c_fire", "pw123")[0]

        delivered_oid = self.repo.create_order(
            {
                "client": "A",
                "address": "Addr 1",
                "phone": "1",
                "desc": "D1",
                "price": 500,
                "zone": "Зона А",
                "priority": "Обычный",
            },
            "Admin",
        )
        active_oid = self.repo.create_order(
            {
                "client": "B",
                "address": "Addr 2",
                "phone": "2",
                "desc": "D2",
                "price": 400,
                "zone": "Зона А",
                "priority": "Обычный",
            },
            "Admin",
        )

        self.assertTrue(self.repo.assign_order(delivered_oid, cid, "Увольняемый"))
        self.assertTrue(
            self.repo.update_order_status(delivered_oid, "Доставлен", "Увольняемый", cid)
        )
        self.assertTrue(self.repo.assign_order(active_oid, cid, "Увольняемый"))

        self.repo.delete_user(cid)

        del_row = self.repo.cursor.execute(
            "SELECT status, courier_id FROM orders WHERE id=?", (delivered_oid,)
        ).fetchone()
        act_row = self.repo.cursor.execute(
            "SELECT status, courier_id FROM orders WHERE id=?", (active_oid,)
        ).fetchone()
        self.assertEqual(del_row, ("Доставлен", None))
        self.assertEqual(act_row, ("Новый", None))

    def test_price_validation_and_csv_export(self):
        self.assertAlmostEqual(parse_price("250,50"), 250.5)
        self.assertEqual(parse_price(0), 0.0)
        with self.assertRaises(ValueError):
            parse_price("-10")
        with self.assertRaises(ValueError):
            parse_price("nan")
        with self.assertRaises(ValueError):
            parse_price("")

        csv_path = os.path.join(self.tmpdir.name, "orders.csv")
        orders = self.repo.get_orders()
        export_orders_to_csv(csv_path, orders)

        with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f, delimiter=";"))
        self.assertEqual(len(rows[0]), 11)
        self.assertEqual(len(rows[1]), 11)
        self.assertEqual(len(rows), len(orders) + 1)

    def test_security_hash_verify_roundtrip(self):
        hashed = Security.hash_password("s3cret!")
        self.assertTrue(Security.verify_password("s3cret!", hashed))
        self.assertFalse(Security.verify_password("wrong", hashed))


if __name__ == "__main__":
    unittest.main()
