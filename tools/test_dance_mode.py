"""Offline checks. No physical serial commands, camera or Tk window."""
from pathlib import Path
import sys
import unittest
import json
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dance_mode import (DEFAULT_LEVEL, DanceRun, LEVELS, PATTERNS, DANCE_PITCH, TRACK_TOLERANCE,
                        dance_target, dance_window, light_preview, save_log)


class Robot:
    def __init__(self, yaw=1.25, pitch=12.5):
        self.pose = [yaw, pitch]
        self.led = "blue"
        self.status = dict(stack_led=True, servo=True, home_calibrated=True,
                           stack_led_pattern=self.led, neck_feedback=True, pet_mask=7)
        self.moves = []
        self.lights = []
        self.touched = False
        self.blocked = False
        self.releases = 0

    def exchange(self, command, field):
        if command == "HOME:release":
            self.releases += 1
            return dict(status="ok", home_released=True)
        if command == "STATUS":
            return self.status
        if command == "PET:read":
            return dict(status="ok", active=self.touched, overlay=0)
        if command == "NECK:read":
            return dict(status="ok", neck_position=self.pose.copy())
        if command.startswith("NECK:"):
            yaw, pitch, verify = map(int, command[5:].split(","))
            assert -100 <= yaw <= 100 and 8 <= pitch <= 24 and verify == 0
            self.moves.append((yaw, pitch))
            if not self.blocked:
                self.pose[:] = yaw, pitch
            return dict(status="ok", neck_sent=True)
        if command.startswith("STACKLED:"):
            self.led = command[9:]
            assert self.led in PATTERNS or self.led in ("dance1", "dance2", "dance3")
            self.lights.append(self.led)
            return dict(status="ok", stack_led=self.led, phase=.5 if self.led.startswith("dance") else None)
        raise AssertionError(command)


class DanceTests(unittest.TestCase):
    def setUp(self):
        self.now = 100.
        clock = patch("dance_mode.time.monotonic", new=lambda: self.now)
        clock.start()
        self.addCleanup(clock.stop)
        self.messages = []
        self.robot = Robot()
        self.run_dance = DanceRun(DEFAULT_LEVEL, 30)

    def tick(self, dt=0.):
        self.now += dt
        job = self.run_dance
        job.heartbeat = self.now
        return job.poll(self.robot.exchange, self.messages.append)

    def test_levels_and_travel_limits(self):
        for n, level in enumerate(LEVELS):
            for yaw in (-100, 1.25, 100):
                for pitch in (-10, -2.5, 0, 8, 12.5, 16, 22, 28, 30):
                    self.robot = Robot(yaw, pitch)
                    self.run_dance = DanceRun(n, 30)
                    self.tick()
                    for _ in range(3001):
                        self.tick(.01)
                        if self.run_dance.done:
                            break
                    self.assertTrue(self.run_dance.done)
                    self.assertTrue(self.messages[-1]["done"])
                    self.assertIn("時間", self.messages[-1]["message"])
                    self.assertEqual(self.robot.led, "blue")
                    self.assertEqual(self.robot.pose, [round(yaw), max(8,min(24,round(pitch)))])
                    moves = self.robot.moves[:-1]
                    self.assertGreaterEqual(len(moves), int(30/(level.interval+.01)))
                    self.assertGreaterEqual(len(self.robot.lights), len(moves))
                    center = max(8 + level.pitch, min(24 - level.pitch, round(pitch)))
                    self.assertTrue(all(abs(y-round(yaw)) <= level.yaw and abs(p-center) <= level.pitch for y,p in moves))
                    self.assertTrue(all(8 <= p <= 24 for y,p in moves))
                    self.assertGreater(len(set(y for y,p in moves)), 3)
                    self.assertGreater(len(set(p for y,p in moves)), 3)
                    self.assertTrue(any(a[0]!=b[0] and a[1]!=b[1] for a,b in zip(moves, moves[1:])))
                    self.assertTrue(all(a != b for a,b in zip(moves, moves[1:])))
                    self.assertTrue({"red", "blue", "green", "rainbow"}.issubset(self.robot.lights))

    def test_five_named_modes(self):
        self.assertEqual([m.name for m in LEVELS], ["そよそよ", "ゆったり", "ノリノリ", "全力", "超全力"])
        self.assertEqual(LEVELS[DEFAULT_LEVEL].name, "ノリノリ")
        for low, high in zip(LEVELS, LEVELS[1:]):
            self.assertLess(low.yaw, high.yaw)
            self.assertLess(low.pitch, high.pitch)
            self.assertGreater(low.interval, high.interval)
            self.assertGreater(low.light_interval, high.light_interval)
        for m in LEVELS:
            self.assertGreaterEqual(m.interval, .5)
            poses = [dance_target((0, 0), step, m) for step in range(32)]
            self.assertEqual(max(abs(y) for y, p in poses), m.yaw)
            self.assertEqual((min(p for _,p in poses),max(p for _,p in poses)), (8, 8+2*m.pitch))
            for (x,y),(a,b) in zip(poses, poses[1:]+poses[:1]):
                self.assertLessEqual(abs(x-a), 36)
                self.assertLessEqual(abs(y-b), 25)

    def test_every_mode_transition(self):
        for origin in ((0,0), (1,12), (-100,30), (100,-30), (80,22)):
            for source in LEVELS:
                for dest in LEVELS:
                    for step in range(32):
                        old = dance_target(origin, step, source)
                        new = dance_target(origin, step+1, dest, old)
                        self.assertLessEqual(abs(old[0]-new[0]),36)
                        self.assertLessEqual(abs(old[1]-new[1]),25)
                        self.assertLessEqual(abs(new[0]-origin[0]),dest.yaw)
                        center = max(8+dest.pitch,min(24-dest.pitch,origin[1]))
                        self.assertLessEqual(abs(new[1]-center),dest.pitch)
                        if source is dest:
                            self.assertEqual(new, dance_target(origin, step+1, dest))

    def test_switch_all_modes_and_restore(self):
        for rgb in (False, True):
            self.robot = Robot(0, 0)
            self.robot.status["dance_rgb"] = rgb
            self.run_dance = DanceRun(0, 0)
            for index in (0, 1, 2, 3, 4, 0, 4, 2):
                self.run_dance.level = index
                self.tick(1.4)
                self.assertFalse(self.run_dance.done)
                if rgb:
                    self.assertEqual(self.robot.led, "dance"+str([1,1,2,3,3][index]))
                else:
                    self.assertIn(self.robot.led, LEVELS[index].colors)
            self.run_dance.cancel.set()
            self.tick()
            self.assertEqual(self.robot.pose, [0,8])
            self.assertEqual(self.robot.led, "blue")

    def test_live_level_change_and_cancel(self):
        self.tick()
        self.assertEqual(self.robot.pose, [1, 8])
        self.run_dance.level = 3
        self.tick(.72)
        self.assertEqual(self.robot.pose, [-15, 11])
        self.run_dance.cancel.set()
        self.tick()
        self.assertEqual(self.robot.led, "blue")
        self.assertEqual(self.robot.pose, [1, 12])
        self.assertTrue(self.run_dance.done)

    def test_continuous_light_refresh_and_stop(self):
        self.robot.status["dance_rgb"] = True
        self.tick()
        self.assertEqual(self.robot.led, "dance2")
        self.assertEqual(self.messages[-1]["phase"], .5)
        self.tick(.4)
        self.assertEqual(len(self.robot.lights), 1)
        self.run_dance.level = 3
        self.tick(.35)
        self.tick(.58)
        self.assertEqual(self.robot.lights, ["dance2", "dance3", "dance3"])
        self.assertEqual(self.robot.pose, [-22, 16])
        self.run_dance.cancel.set()
        self.tick()
        self.assertEqual(self.robot.led, "blue")
        self.assertEqual(self.robot.pose, [1, 12])

    def test_dance_turns_inside_limits_even_after_switching(self):
        for origin in ((100,30), (-100,-10), (-99,30), (98,-4), (0,6)):
            self.robot = Robot(*origin)
            self.run_dance = DanceRun(4, 0)
            self.robot.status["dance_rgb"] = True
            for index in (4, 0, 1, 2, 3, 4):
                self.run_dance.level = index
                for _ in range(34):
                    self.tick(1.3)
                    self.assertFalse(self.run_dance.done)
                    y, p = self.robot.moves[-1]
                    self.assertLess(abs(y), 100)
                    self.assertLess(abs(p), 30)
                    if index == 4:
                        self.assertLessEqual(abs(y),94)
                        self.assertLessEqual(abs(p),24)
                        self.assertTrue(self.messages[-1]["adjusted"])
            self.run_dance.cancel.set()
            self.tick()
            self.assertEqual(self.robot.pose, [origin[0], max(8,min(24,origin[1]))])

    def test_progress_allows_one_extra_read(self):
        self.robot = Robot(0,16)
        self.run_dance = DanceRun(4,0)
        self.tick()
        self.robot.pose[1] = 16
        self.tick(.51)
        self.robot.pose[1] = 13
        self.tick(.16)
        self.assertFalse(self.run_dance.done)
        self.assertEqual(len(self.robot.moves),1)
        self.robot.pose[1] = 9
        self.tick(.16)
        self.assertEqual(len(self.robot.moves),2)
        self.assertFalse(self.run_dance.done)

    def test_late_arrival_trims_one_side_for_this_dance_only(self):
        self.robot = Robot(0,6)
        job = self.run_dance = DanceRun(4,0)
        for _ in range(3):
            self.tick(.51)
        while job.target[1] < 23 and job.step < 20:
            self.tick(.51)
        self.assertEqual(job.target[1],24)
        self.robot.pose[1] = 18
        self.tick(.51)
        self.robot.pose[1] = 22
        self.tick(.16)
        self.assertEqual(job.bounds[1],(8,22))
        for _ in range(80):
            self.tick(.51)
            self.assertFalse(job.done)
            self.assertLessEqual(job.target[1],22)
        self.assertEqual(DanceRun(4,0).bounds[1],(8,24))

    def test_explicit_range_rejection_replans_without_repeated_probes(self):
        for rgb in (True,False):
            self.robot = Robot(0,16)
            self.robot.status["dance_rgb"]=rgb
            self.run_dance = DanceRun(4,0)
            rejected=[]
            exchange=self.robot.exchange
            def limited(cmd,field):
                if cmd.startswith("NECK:") and cmd!="NECK:read":
                    y,p,_=map(int,cmd[5:].split(","))
                    if y > 22 or p > 21:
                        rejected.append((y,p))
                        return dict(status="error",error="neck angle outside range")
                return exchange(cmd,field)
            self.robot.exchange=limited
            for _ in range(150):
                self.tick(.51)
                self.assertFalse(self.run_dance.done)
            self.assertTrue(self.messages[-1]["adjusted"])
            self.assertEqual(len(rejected),2)
            self.assertEqual(len(set(rejected)),2)
            self.assertEqual(len(self.robot.moves),150)
            self.assertEqual(len(self.robot.lights),150)
            self.assertTrue(all(a!=b for a,b in zip(self.robot.moves,self.robot.moves[1:])))

    def test_no_recovery_on_fault_or_repeated_range_error(self):
        for error, count in (("servo not ready",1), ("home position not reached",1),
                             ("neck angle outside range",2)):
            self.robot=Robot(0,16)
            self.run_dance=DanceRun(4,0)
            exchange=self.robot.exchange
            attempts=[]
            def reject(cmd,field):
                if cmd.startswith("NECK:") and cmd!="NECK:read":
                    attempts.append(cmd)
                    return dict(status="error",error=error)
                return exchange(cmd,field)
            self.robot.exchange=reject
            self.tick()
            self.assertTrue(self.run_dance.done)
            self.assertEqual(len(attempts),count)
            self.assertEqual(len(set(attempts)),count)
            self.assertFalse(self.robot.lights)

    def test_bad_feedback_and_stall_after_progress_stop(self):
        for last in (float("nan"), -31., 13.):
            self.robot = Robot(0,16)
            self.run_dance=DanceRun(4,0)
            self.tick()
            for i,p in enumerate((16,13,last)):
                self.robot.pose[1]=p
                self.tick(.51 if i==0 else .16)
            self.assertTrue(self.run_dance.done)
            self.assertEqual(len(self.robot.moves),1)
            self.assertEqual(self.robot.led,"blue")

    def test_yaw_stall_stops_both_axes(self):
        self.robot.status["dance_rgb"] = True
        self.tick()
        self.tick(.8)
        self.robot.pose[0] = 1
        self.tick(.75)
        self.tick(.16)
        self.assertTrue(self.run_dance.done)
        self.assertEqual(len(self.robot.moves), 2)
        self.assertEqual(self.robot.led, "blue")

    def test_choreography_and_highlights(self):
        for index, level in enumerate(LEVELS):
            frames = [light_preview(i/32, index) for i in range(128)]
            self.assertTrue(all(len(set(frame))>=8 for frame in frames))
            for lamp in range(12):
                pixels = [bytes.fromhex(f[lamp][1:]) for f in frames]
                values = [max(p) for p in pixels]
                self.assertGreater(max(values)-min(values), 90)
                self.assertGreaterEqual(min(values), 44)
                self.assertLessEqual(max(values), 238)
            for step in range(16):
                x,y = dance_target((0,0), step, level)
                self.assertEqual(dance_target((0,0), step+16, level), (-x,y))

    def test_no_motion_if_unavailable_or_busy(self):
        for attrs in (dict(home_calibrated=False), dict(servo=False), dict(stack_led=False),
                      dict(neck_feedback=False), dict(stack_led_pattern="unknown"),
                      dict(mic_recording=True), dict(playing=True), dict(queued=1)):
            self.robot = Robot()
            self.robot.status.update(attrs)
            self.run_dance = DanceRun(0, 0)
            self.tick()
            self.assertTrue(self.run_dance.done)
            self.assertFalse(self.robot.moves or self.robot.lights)
        for pitch in (0, -35, -30, -26, -11, float("nan")):
            self.robot = Robot(0, pitch)
            self.robot.touched = pitch == 0
            self.run_dance = DanceRun(0, 0)
            self.tick()
            self.assertTrue(self.run_dance.done)
            self.assertFalse(self.robot.moves or self.robot.lights)

    def test_stall_rechecks_then_no_more_motion(self):
        self.robot.blocked = True
        self.tick()
        self.tick(.75)
        self.assertFalse(self.run_dance.done)
        self.tick(.16)
        self.assertTrue(self.run_dance.done)
        self.assertEqual(len(self.robot.moves), 1)
        self.assertEqual(self.robot.led, "blue")

    def test_replay_low_pitch_stop(self):
        # The old run stalled at -1.562 degrees after asking for -6 at 6.5 s.
        self.robot = Robot(-26.562, -2.5)
        self.robot.status["dance_rgb"]=True
        self.run_dance = DanceRun(0, 30)
        exchange = self.robot.exchange
        def measured(cmd, field):
            prior = self.robot.pose[:]
            reply = exchange(cmd, field)
            if cmd.startswith("NECK:") and cmd != "NECK:read":
                for axis, dead_zone in enumerate((2.2, 1.6)):
                    delta = prior[axis]-self.robot.pose[axis]
                    self.robot.pose[axis] += max(-dead_zone, min(dead_zone, delta))
                self.robot.pose[1] = max(-1.562,self.robot.pose[1])
            return reply
        self.robot.exchange=measured
        for i in range(3101):
            self.tick(.01)
            if self.run_dance.done:
                break
        self.assertIn("時間",self.messages[-1]["message"])
        self.assertGreater(len(self.robot.moves),22)
        self.assertEqual(min(p for y,p in self.robot.moves),8)
        self.assertEqual(self.robot.moves[-1],(-27,8))
        self.assertFalse(self.robot.releases)

    def test_stop_on_obstruction_releases_without_new_pose(self):
        self.robot=Robot(0,16)
        self.robot.blocked=True
        self.run_dance=DanceRun(4,0)
        self.tick()
        self.tick(.51)
        self.tick(.16)
        self.assertTrue(self.run_dance.done)
        self.assertEqual(self.robot.moves,[(0,8)])
        self.assertEqual(self.robot.releases,1)
        self.assertEqual(self.robot.led,"blue")
        self.assertIn("目標に届かない",self.messages[-1]["message"])
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/"report.json"
            save_log(self.run_dance,self.messages[-1]["message"],path)
            report=json.loads(path.read_text("utf8"))
            self.assertEqual(report["events"][-2]["measured"],[0,16])
            self.assertEqual(report["events"][-2]["target"],[0,8])
            self.assertEqual(report["events"][-1]["event"],"stop")

    def test_no_return_move_if_cancelled_during_recheck(self):
        self.robot=Robot(0,16)
        self.robot.blocked=True
        self.run_dance=DanceRun(4,0)
        self.tick()
        self.tick(.51)
        self.run_dance.cancel.set()
        self.tick()
        self.assertTrue(self.run_dance.done)
        self.assertEqual(self.robot.moves,[(0,8)])
        self.assertEqual(self.robot.releases,1)

    def test_long_reversal_uses_extra_settling_only_after_lag(self):
        self.robot=Robot(0,16)
        job=self.run_dance=DanceRun(4,0)
        self.tick()
        self.assertAlmostEqual(job.next_move-self.now,.50)
        self.robot.pose[1]=14
        self.tick(.51)
        self.robot.pose[1]=9
        self.tick(.16)
        self.assertTrue(job.late_turn)
        self.assertGreater(job.next_move-self.now,.55)
        self.assertEqual(TRACK_TOLERANCE,4)

    def test_untimed_dance_switches_modes_with_intermittent_lag(self):
        self.robot = Robot(0, -2.5)
        self.robot.status["dance_rgb"] = True
        job = self.run_dance = DanceRun(0, 0)
        exchange = self.robot.exchange
        def delayed(command, field):
            reply = exchange(command, field)
            if command == "NECK:read" and job.target and job.recheck is None and job.step % 8 == 0:
                reply["neck_position"][0] += 5
            return reply
        self.robot.exchange = delayed
        for i in range(7500):
            job.level = (i // 500) % 5
            self.tick(.02)
            self.assertFalse(job.done)
        self.assertTrue(job.late_turn)
        self.assertGreater(len(self.robot.moves), 150)
        self.assertEqual({m["level"] for m in self.messages}, set(range(5)))
        self.assertEqual(len(job.history), 96)
        job.cancel.set()
        self.tick()
        self.assertTrue(job.done)
        self.assertEqual(self.robot.led, "blue")
        self.assertEqual(self.messages[-1]["done"], True)

    def test_late_camera_drops_accent_instead_of_burst(self):
        self.tick()
        self.tick(.65)
        self.assertEqual(len(self.robot.lights), 1)
        self.tick(1.3)
        self.assertEqual(len(self.robot.lights), 2)
        self.assertEqual(len(self.robot.moves), 2)
        self.tick(.05)
        self.assertEqual(len(self.robot.moves), 2)

    def test_cancel_before_begin_and_heartbeat_timeout(self):
        self.run_dance.cancel.set()
        self.tick()
        self.assertFalse(self.robot.moves or self.robot.lights)
        self.run_dance = DanceRun(0, 0)
        self.tick()
        self.now += 2.1
        self.run_dance.poll(self.robot.exchange, self.messages.append)
        self.assertTrue(self.run_dance.done)
        self.assertEqual(self.robot.pose, [1, 12])
        self.assertEqual(self.robot.led, "blue")

    def test_led_failure_stops_moves(self):
        original = self.robot.exchange
        def reject(cmd, field):
            if cmd == "STACKLED:red":
                return dict(status="error", error="stack led not ready")
            return original(cmd, field)
        self.robot.exchange = reject
        self.tick()
        self.assertTrue(self.run_dance.done)
        self.assertIn("LED", self.messages[-1]["message"])
        self.assertEqual(len(self.robot.moves), 1)
        self.assertEqual(self.robot.led, "blue")


if __name__ == "__main__":
    unittest.main()
