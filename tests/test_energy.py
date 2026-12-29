import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "simulator"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "modbus"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "pipeline"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "ml"))
from energy_sim import (Sample, generate, integrate_energy,  # noqa: E402
                        energy_cost_eur, detect_anomalies, summarise)
from modbus_sim import RegisterBank, rtu_read_response, crc16_modbus  # noqa: E402
from pipeline import connect, ingest, hourly_aggregate  # noqa: E402

def const_samples(power=100.0, hours=2, step=60):
    n = int(hours*3600/step)
    return [Sample(i*step, 12.0, power/12, power, 0, 0, 0, 0)
            for i in range(n+1)]

class TestEnergy(unittest.TestCase):
    def test_constant_power_integration(self):
        s = const_samples(100, 2)
        self.assertAlmostEqual(integrate_energy(s), 200.0, places=6)
    def test_trapezoidal_ramp(self):
        s = [Sample(0,12,0,0,0,0,0,0), Sample(3600,12,10,120,0,0,0,0)]
        self.assertAlmostEqual(integrate_energy(s), 60.0, places=6)
    def test_cost(self):
        self.assertAlmostEqual(energy_cost_eur(1000, 0.32), 0.32)
        self.assertAlmostEqual(energy_cost_eur(0), 0.0)
    def test_generated_day_plausible(self):
        s = generate(24, 60, seed=1)
        summ = summarise(s)
        self.assertTrue(500 < summ["energy_wh"] < 2000)
        self.assertGreater(summ["peak_power_w"], summ["avg_power_w"])
        self.assertTrue(all(x.voltage_v > 10 for x in s))
    def test_overcurrent_detected(self):
        s = const_samples(300, 0.1, 10)  # 25 A at 12 V
        kinds = [a.kind for a in detect_anomalies(s)]
        self.assertIn("overcurrent", kinds)
    def test_no_false_overcurrent_normal(self):
        s = generate(24, 60, seed=42)
        kinds = [a.kind for a in detect_anomalies(s)]
        self.assertNotIn("overcurrent", kinds)

class TestModbus(unittest.TestCase):
    def test_crc_valid(self):
        bank = RegisterBank(); bank.update_channel(0, 12.0, 1.0, 12.0, 100)
        frame = rtu_read_response(1, bank, 40001, 8)
        self.assertEqual(crc16_modbus(frame), 0)
    def test_scaling(self):
        bank = RegisterBank(); bank.update_channel(0, 12.05, 4.583, 55.2, 1234.5)
        self.assertEqual(bank.get(40001), 1205)
        self.assertEqual(bank.get(40002), 4583)
        self.assertEqual(bank.get(40003), 552)

class TestPipeline(unittest.TestCase):
    def test_ingest_and_aggregate(self):
        db = connect()
        for h in range(3):
            ingest(db, {"voltage_v":12,"current_a":1,"power_w":12,
                        "energy_wh":12*h,"peak_a":1,"overcurrent":False},
                   h*3600)
        db.commit()
        self.assertEqual(len(hourly_aggregate(db)), 3)

class TestML(unittest.TestCase):
    def test_anomaly_evaluation_runs(self):
        from anomaly_ml import evaluate
        r = evaluate()
        self.assertGreaterEqual(r["metrics"]["precision"], 0.9)
        self.assertEqual(r["scenarios"]["normal"]["windows_flagged"], 0)
    def test_disaggregation_accuracy(self):
        from disaggregation import evaluate
        r = evaluate()
        self.assertGreater(r["accuracy"], 0.85)

if __name__ == "__main__":
    unittest.main()
