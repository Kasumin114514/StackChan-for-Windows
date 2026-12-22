"""Offline tests only. Transports are mocks even when Wi-Fi is available."""
import json
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent))
from walk_link import WalkSession, can_turn, parse_host, request, stick, walk_rates
from walk_rig import Phase, StriderRig, kinematics
from walk_pad import steering, pad_speed

BASE = dict(drive=0, limit=80, invert=0, smile=0, volt=4.07, pos=500, calib=0, center=-1)


class Pad(unittest.TestCase):
    def test_forward_backward_turns_and_neutral(self):
        for x, y, direction in [(0,0,0),(.13,.14,0),(0,-.9,1),(0,.9,-1),
                                (-1,0,-2),(1,0,2),(.6,-.8,1),(-.8,.6,-2)]:
            self.assertEqual(steering(x,y)[0],direction)
        self.assertEqual(steering(.7,-.71,2)[0],2)
        self.assertEqual(steering(.68,-.7,1)[0],1)
        self.assertEqual(steering(.4,-.85,2)[0],1)
        self.assertEqual(steering(0,.15,1),(0,0.))

    def test_pad_respects_ceiling(self):
        for limit in (20, 35, 80, 100):
            rates=walk_rates(limit)
            for maximum in (10,20,limit):
                speeds=[pad_speed(rates,maximum,steering(0,-.28-i*.01)[1]) for i in range(102)]
                self.assertEqual(speeds,sorted(speeds))
                self.assertTrue(all(s in rates and 10<=s<=maximum for s in speeds))
                self.assertEqual(speeds[-1],maximum)
        self.assertEqual(pad_speed(range(5,81),40,0),5)
        self.assertEqual(pad_speed(range(5,81),40,1),40)


class Geometry(unittest.TestCase):
    def test_cycle_and_axes(self):
        travel, feet, _ = kinematics(0)
        self.assertEqual(feet, kinematics(120)[1])
        self.assertAlmostEqual(kinematics(-.5)[0] + 16.028, kinematics(119.5)[0], places=3)
        for f in range(120):
            _, points, support = kinematics(f)
            self.assertTrue(set(support).issubset(range(4)))
            for leg, (x,y,z) in enumerate(points):
                self.assertEqual(x > 0, leg < 2)
                self.assertEqual(y > 0, leg in (1,3))
                self.assertLess(z, 0)

    def test_draw(self):
        rig = StriderRig()
        self.addCleanup(rig.close)
        def draw(i):
            return rig.render(300,202,i,34,19,1.04,0,0,15)
        start=draw(0)
        self.assertEqual(start,draw(120))
        self.assertEqual(len(start),300*202*3)
        self.assertNotEqual(start,draw(25.5))
        turned=rig.render(300,202,0,34,19,1.04,0,0,15,heading=90.)
        self.assertNotEqual(start,turned)
        shifted=rig.render(300,202,0,34,19,1.04,0,0,15,heading=90.,sideways=5.)
        self.assertNotEqual(turned,shifted)

    def test_sync_and_missing_samples(self):
        p=Phase()
        self.assertFalse(p.align(0))
        p.sample(500,1,False)
        self.assertTrue(p.align(90))
        p.sample(468,1.1,True)
        self.assertAlmostEqual(-3*p.value(1.4),80)
        for raw in (-1,3,1022):
            p.sample(raw,1.6,True)
            self.assertFalse(p.valid)
            self.assertFalse(p.align(120))
            self.assertAlmostEqual(-3*p.value(2),80)
        p.sample(468,2.1,False)
        self.assertTrue(p.align(90,True))
        p.sample(436,2.2,True)
        self.assertAlmostEqual(-3*p.value(2.4),100)

    def test_wrap_and_spike(self):
        p=Phase()
        p.sample(50,1,False)
        p.align(0)
        p.sample(550,1.04,True)
        self.assertFalse(p.valid)
        p.sample(990,1.2,True)
        self.assertTrue(p.valid)
        self.assertAlmostEqual(p.value(1.5),212*120/1152)


class Protocol(unittest.TestCase):
    def test_host(self):
        self.assertEqual(parse_host("http://192.168.4.1/"),"192.168.4.1")
        self.assertEqual(parse_host("Strider.local"),"strider.local")
        for host in ("127.0.0.1","192.168.4.255","192.168.4.1:80","example.com","1.2.3.4",
                     "http://user:pw@192.168.4.1","192.168.4.1/api/stop","https://strider.local",""):
            with self.assertRaises(ValueError,msg=host):
                parse_host(host)

    def test_rates_match_firmware(self):
        for limit in range(20, 101):
            rates = walk_rates(limit)
            self.assertEqual(rates[10], 15)
            self.assertEqual(rates[limit], 100)
            self.assertEqual(list(rates), sorted(set(10+(axis-15)*(limit-10)//85
                                                    for axis in range(15,101))))
            for percent, axis in rates.items():
                self.assertEqual(10+(axis-15)*(limit-10)//85, percent)
        self.assertEqual(walk_rates(80)[20], 28)
        for limit in (19, 101):
            with self.assertRaises(ValueError):
                walk_rates(limit)

    def test_directions(self):
        self.assertEqual(stick(1,600),'stick?x=0&y=100')
        self.assertEqual(stick(-1,2),'stick?x=0&y=-15')
        self.assertEqual(stick(2,65),'stick?x=100&y=0')
        self.assertEqual(stick(-2,70),'stick?x=-100&y=0')
        self.assertFalse(can_turn(BASE))
        self.assertFalse(can_turn(dict(BASE,calib=2)))
        self.assertTrue(can_turn(dict(BASE,calib=2,center=300)))

    @patch('walk_link.HTTPConnection')
    def test_http(self,create):
        conn=create.return_value
        reply=conn.getresponse.return_value
        reply.status=200
        reply.getheader.return_value="application/json; charset=utf-8"
        reply.read.return_value=json.dumps(BASE).encode()
        self.assertEqual(request("192.168.4.1","state"),BASE)
        self.assertEqual(conn.request.call_args.args[:2],("GET","/api/state"))
        for bad in ({},None,dict(BASE,pos=2048),dict(BASE,volt=float('nan')),dict(BASE,drive=True)):
            reply.read.return_value=json.dumps(bad).encode()
            with self.assertRaises(ValueError):
                request("192.168.4.1","state")
        reply.status=302
        with self.assertRaises(ValueError):
            request("192.168.4.1","state")
        conn.close.assert_called()


class Control(unittest.TestCase):
    def until(self,test):
        end=time.monotonic()+2.5
        while not test():
            self.assertLess(time.monotonic(),end,self.calls)
            time.sleep(.01)

    def session(self,fail=None):
        self.calls=[]
        state=BASE.copy()
        def fake(host,path):
            self.calls.append(path)
            if path=="stop":
                state.update(drive=0,calib=0)
                if fail=="total":
                    raise TimeoutError
            elif path=="calibrate":
                state.update(calib=1)
            elif path.startswith("stick"):
                if fail and self.calls.count(path)>1:
                    raise TimeoutError
                state.update(drive=1)
            return state.copy()
        s=WalkSession("192.168.4.1",transport=fake)
        self.addCleanup(s.close)
        self.until(lambda:s.state is not None)
        return s

    def test_idle_retry(self):
        self.calls=[]
        def fake(host,path):
            self.calls.append(path)
            if len(self.calls)<3:
                raise TimeoutError
            return BASE.copy()
        with patch("walk_link.socket.gethostbyname",side_effect=[__import__("socket").gaierror(), "192.168.4.1"]):
            s=WalkSession("strider.local",transport=fake)
            self.addCleanup(s.close)
            self.until(lambda:s.state is not None)
            self.assertTrue(s.pad_available())
            self.assertEqual(s.resolved,"192.168.4.1")
            self.assertTrue(s.close())
        self.assertEqual(self.calls,["state"]*3)

    def test_idle_retry_limit(self):
        self.calls=[]
        def fake(host,path):
            self.calls.append(path)
            raise TimeoutError
        s=WalkSession("192.168.4.1",transport=fake)
        self.addCleanup(s.close)
        self.until(lambda:not s.thread.is_alive())
        self.assertTrue(s.failure)
        self.assertEqual(self.calls,["state"]*3)
        self.assertFalse(s.pad_available())

    def test_remember_private_only(self):
        import tempfile
        from walk_link import last_host, remember_host
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"last.txt"
            self.assertEqual(last_host(p),"strider.local")
            remember_host("192.168.1.11",p)
            remember_host("8.8.8.8",p)
            self.assertEqual(last_host(p),"192.168.1.11")
            p.write_text("invalid")
            self.assertEqual(last_host(p),"strider.local")

    def test_change_speed_while_held(self):
        session = self.session()
        rates = walk_rates(session.state["limit"])
        self.assertTrue(session.press(1, rates[20]))
        self.until(lambda: "stick?x=0&y=28" in self.calls)
        for percent, axis in ((55,70), (10,15), (80,100)):
            marker = len(self.calls)
            self.assertTrue(session.renew(rates[percent]))
            self.until(lambda: f"stick?x=0&y={axis}" in self.calls[marker:])
            self.assertNotIn("stop", self.calls)
        session.stop()
        self.until(lambda: "stop" in self.calls)
        self.assertFalse(session.renew(rates[20]))
        self.assertTrue(session.close())
        self.assertTrue(all(p=="state" or p=="stop" or p.startswith("stick?x=0&y=")
                            for p in self.calls))

    def test_wait_for_stop_before_next_direction(self):
        import threading
        entered, resume = threading.Event(), threading.Event()
        def fake(host,path):
            if path=="stop":
                entered.set()
                resume.wait(1)
            return dict(BASE,drive=1 if path.startswith("stick") else 0)
        s=WalkSession("192.168.4.1",transport=fake)
        self.addCleanup(s.close)
        self.addCleanup(resume.set)
        self.calls=[]
        self.until(s.pad_available)
        self.assertTrue(s.press(1,25))
        self.until(lambda:s.state["drive"]==1)
        s.stop()
        self.assertTrue(entered.wait(1))
        self.assertFalse(s.pad_available())
        self.assertFalse(s.press(-1,25))
        resume.set()
        self.until(s.pad_available)
        s.close()
        self.assertFalse(s.pad_available())

    def test_deadman(self):
        s=self.session()
        self.assertFalse(s.press(-2,30))
        self.assertTrue(all(p=="state" for p in self.calls))
        self.assertTrue(s.press(1,30))
        self.until(lambda:'stop' in self.calls)
        self.assertEqual(s.direction,0)
        self.assertFalse(s.renew(30))
        self.assertTrue(s.close())
        self.assertFalse(s.press(1,30))
        self.assertFalse(any(p.startswith("stick") for p in self.calls[self.calls.index("stop"):]))

    def test_network_failure(self):
        for fail in ("stick","total"):
            s=self.session(fail)
            self.assertTrue(s.press(1,30))
            self.until(lambda:not s.thread.is_alive())
            self.assertEqual(self.calls[-1],"stop")
            self.assertEqual(s.direction,0)
            self.assertFalse(s.press(1,55))
            self.assertIn("停止未確認" if fail=="total" else "停止応答",s.failure)

    def test_calibration_interlock_and_close(self):
        s=self.session()
        self.assertTrue(s.start_calibration())
        self.until(lambda:s.state["calib"]==1)
        self.assertFalse(s.press(1,30))
        self.assertFalse(s.start_calibration())
        self.assertTrue(s.close())
        self.assertEqual(self.calls[-1],"stop")


if __name__=='__main__':
    unittest.main()
