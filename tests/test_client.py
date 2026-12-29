"""End-to-end tests: the real client against the simulator.  python -m unittest discover tests"""
import os
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "client"), os.path.join(ROOT, "simulator")]
import pc_control as pc      # noqa: E402
import simulator as sim      # noqa: E402

pc.LOG_FILE = os.path.join(tempfile.mkdtemp(), "test.log")


class Base(unittest.TestCase):
    def world(self, state="off"):
        w = sim.World(boot_s=1, off_s=1, pc=state)
        pc.CFG.clear()
        pc.CFG.update(sim.start(w))
        return w


class PowerCycle(Base):
    def test_wake_then_every_off_state(self):
        w = self.world()
        self.assertEqual(pc.status()[0], "off")
        for cmd in ("shutdown", "hibernate", "sleep"):
            with self.subTest(cmd):
                self.assertTrue(pc.run("wake").startswith("done wake"))
                self.assertEqual(w.pc, "on")
                self.assertTrue(pc.run(cmd).startswith("done " + cmd))
                self.assertEqual((w.pc, w.last), ("off", cmd))

    def test_wake_on_each_board_route(self):
        for kw in (dict(route="cable", lan=False), dict(route="cable", net=False), dict(route="wifi", lan=False)):
            with self.subTest(kw):
                self.world()
                self.assertTrue(pc.run("wake", **kw).startswith("done wake"))

    def test_status_when_on(self):
        self.world("on")
        self.assertEqual(pc.status()[0], "on")


class Security(Base):
    def test_forged_command_is_ignored(self):
        w = self.world()
        line = pc.sign(f"v1|wake|auto|{int(time.time())}|00aa")
        self.assertIsNone(w.handle(line.replace("wake", "sleep"), "esp"))
        self.assertIsNone(w.handle(line[:-1] + ("0" if line[-1] != "0" else "1"), "esp"))
        self.assertIsNotNone(w.handle(line, "esp"))

    def test_old_command_is_ignored(self):
        w = self.world()
        self.assertIsNone(w.handle(pc.sign(f"v1|wake|auto|{int(time.time()) - 3600}|00bb"), "esp"))

    def test_replay_does_not_run_twice(self):
        w = self.world("on")
        line = pc.sign(f"v1|shutdown|auto|{int(time.time())}|00cc")
        first = w.handle(line, "esp")
        time.sleep(1.3)
        w.pc = "on"
        self.assertEqual(w.handle(line, "esp"), first)
        time.sleep(1.3)
        self.assertEqual(w.pc, "on")

    def test_client_rejects_forged_or_foreign_replies(self):
        w = self.world()
        good = w.reply("esp", "n1", "done wake")
        self.assertEqual(pc.open_reply(good, "n1"), ("esp", "done wake"))
        self.assertIsNone(pc.open_reply(good, "n2"))
        self.assertIsNone(pc.open_reply(good.replace("wake", "fake"), "n1"))


if __name__ == "__main__":
    unittest.main()
