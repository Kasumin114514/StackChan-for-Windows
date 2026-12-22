"""Offline UI regression checks for StackChan navigation and controls."""
from pathlib import Path
import sys
import time
import tkinter as tk
import tkinter.font as tkfont
from unittest.mock import Mock, patch
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import stackchan_app as gui
from module_llm import ModuleLLM
from face_tracking import follow_target


class Tabs(unittest.TestCase):
    def setUp(self):
        self.root=tk.Tk()
        self.root.attributes("-alpha",0.0)
        self.addCleanup(self.close_root)
        self.errors=[]
        self.root.report_callback_exception=lambda typ,x,tb:self.errors.append(str(x))
        ports = patch("stackchan_app.serial_ports", return_value=[])
        ports.start()
        self.addCleanup(ports.stop)
        with patch("conversation.read_saved_address",return_value=""):
            self.app=gui.StartScreen(self.root)
        self.addCleanup(self.app.robot.disconnect)

    def close_root(self):
        for token in self.root.tk.splitlist(self.root.tk.call("after","info")):
            self.root.tk.call("after","cancel",token)
        self.root.destroy()

    def check(self):
        self.root.update()
        self.assertFalse(self.errors)

    def test_sidebar_and_shortcuts(self):
        app=self.app
        order=("表情・音量","なでなで","セリフ","首の操作","ダンス","歩行","顔追従")
        self.assertEqual(tuple(app.nav),("ホーム",)+order)
        self.assertEqual(set(app.views.pages), {"ホーム", "Module LLM", *order})
        self.assertEqual(tuple(app.home_links),order)
        for size in ("1024x650","1240x720"):
            self.root.geometry(size)
            self.check()
            for b in [*app.nav.values(), *app.home_links.values(),app.guide_button]:
                label_width=tkfont.Font(root=self.root,font=app.style.lookup(b.cget("style"),"font")).measure(b.cget("text"))
                self.assertTrue(b.winfo_ismapped(),b.cget('text'))
                self.assertGreaterEqual(b.winfo_width(),label_width+4,(size,b.cget('text')))
                self.assertLessEqual(b.winfo_rooty()+b.winfo_height(),self.root.winfo_rooty()+self.root.winfo_height())
        for source in (app.nav,app.home_links):
            for name in order:
                source[name].invoke()
                self.check()
                self.assertEqual(app.views.current,name)
                self.assertEqual([n for n,b in app.nav.items() if b.instate(["selected"])],[name])
                self.assertIsNone(app.robot.session)
                self.assertIsNone(app.robot.walk.link)
                self.assertIsNone(app.robot.dance.job)
                self.assertIsNone(app.robot.follow_started)
                self.assertIsNone(app.robot.camera_started)
                self.assertIsNone(app.mode_dialog)
                app.nav["ホーム"].invoke()
                self.check()
                self.assertEqual(app.robot.conversation.api_state.get(),"off")

    def open_modes(self):
        self.app.mode_button.invoke()
        self.check()
        self.assertIsNotNone(self.app.mode_dialog)
        return self.app.mode_dialog

    def test_mode_menu_navigation_never_boots_or_connects(self):
        app = self.app
        self.assertEqual(app.mode_button.cget("text"), "モード切替")
        with patch("mode_panel.last_mode", return_value="通常"), \
             patch("mode_panel.switch_worker") as switch, patch.object(app.robot, "connect") as usb, \
             patch.object(app.robot.walk, "connect") as wifi:
            for size in ("1024x650", "1240x720"):
                self.root.geometry(size)
                self.check()
                current = "normal"
                for mode, screen in [("llm", "Module LLM"), ("walk", "歩行"), ("normal", "ホーム")]:
                    dialog = self.open_modes()
                    self.assertIn("モード切替", dialog.window.title())
                    self.assertEqual([btn.cget("text") for btn in dialog.buttons.values()],
                                     ["通常モード", "Module LLM 会話モード", "歩行モード"])
                    self.assertLessEqual(dialog.window.winfo_height(), self.root.winfo_height())
                    self.assertLessEqual(dialog.window.winfo_width(), self.root.winfo_width())
                    for key, btn in dialog.buttons.items():
                        self.assertEqual(btn.instate(["selected"]), key == current)
                        self.assertTrue(btn.winfo_ismapped())
                        self.assertGreaterEqual(btn.winfo_width(), btn.winfo_reqwidth())
                    self.assertTrue(dialog.walk.instate(["disabled"]))
                    dialog.buttons[mode].invoke()
                    self.check()
                    self.assertIsNone(app.mode_dialog)
                    self.assertEqual(app.views.current, screen)
                    self.assertFalse(app.robot.walk.arm.get())
                    self.assertFalse(app.robot.walk.live)
                    current = mode
            self.assertEqual(app.robot.conversation.api_state.get(), "off")
            switch.assert_not_called()
            usb.assert_not_called()
            wifi.assert_not_called()

    def test_walk_mode_uses_last_boot_only_as_a_hint(self):
        app = self.app
        with patch("mode_panel.last_mode", return_value="歩行"), \
             patch.object(app.robot.walk, "connect") as wifi, patch("mode_panel.switch_worker") as switch:
            self.open_modes().buttons["walk"].invoke()
            self.check()
            self.assertEqual(app.views.current, "歩行")
            self.assertTrue(app.robot.walk.live)
            self.assertIsNone(app.robot.walk.link)
            self.assertFalse(app.robot.walk.arm.get())
            dialog = self.open_modes()
            self.assertTrue(dialog.buttons["walk"].instate(["selected"]))
            dialog.buttons["normal"].invoke()
            self.check()
            self.assertEqual(app.views.current, "ホーム")
            wifi.assert_not_called()
            switch.assert_not_called()

    def test_boot_controls_are_separate_from_screen_selection(self):
        app = self.app
        app.port.set("COM3")
        with patch("mode_panel.DATA") as data, patch("mode_panel.last_mode", return_value="通常"), \
             patch("mode_panel.switch_worker") as worker:
            data.__truediv__.return_value.is_file.return_value = True
            data.__truediv__.return_value.is_dir.return_value = True
            dialog = self.open_modes()
            self.assertTrue(dialog.available)
            self.assertTrue(dialog.normal.instate(["disabled"]))
            self.assertTrue(dialog.walk.instate(["disabled"]))
            dialog.confirm.invoke()
            self.assertTrue(dialog.walk.instate(["!disabled"]))
            self.assertTrue(dialog.normal.instate(["!disabled"]))
            dialog.buttons["walk"].invoke()
            self.check()
            worker.assert_not_called()
            dialog = self.open_modes()
            self.assertFalse(dialog.ok.get())
            self.assertTrue(dialog.walk.instate(["disabled"]))
            dialog.close()

    def test_llm_uses_modes_only_without_port_or_boot_change(self):
        app = self.app
        chat = app.robot.conversation
        self.assertNotIn(chat.page_name, app.nav)
        self.assertNotIn(chat.page_name, app.home_links)
        app.nav["セリフ"].invoke()
        with patch("mode_panel.DATA", Path(__file__).parent / "no-device-data"), \
             patch("mode_panel.switch_worker") as switch, patch("conversation.ModuleLLM") as client, \
             patch.object(app.robot, "disconnect") as disconnect:
            for size in ("1024x650", "1240x720"):
                self.root.geometry(size)
                self.check()
                dialog = self.open_modes()
                self.assertFalse(dialog.available)
                self.assertFalse(dialog.ok.get())
                self.assertTrue(dialog.llm.instate(["!disabled"]))
                self.assertTrue(dialog.llm.winfo_ismapped())
                with self.assertRaises(ValueError):
                    dialog.start("llm")
                dialog.llm.invoke()
                self.check()
                self.assertIsNone(app.mode_dialog)
                self.assertEqual(app.views.current, chat.page_name)
                self.assertEqual(chat.api_state.get(), "disconnected")
                self.assertTrue(chat.record_button.instate(["disabled"]))
                self.assertFalse(any(b.instate(["selected"]) for b in app.nav.values()))
                for w in (chat.back_button, chat.check_button, chat.record_button, chat.text_button):
                    self.assertTrue(w.winfo_ismapped())
                    self.assertLessEqual(w.winfo_rootx()+w.winfo_width(),app.views.winfo_rootx()+app.views.winfo_width())
                    self.assertLessEqual(w.winfo_rooty()+w.winfo_height(),app.views.winfo_rooty()+app.views.winfo_height())
                chat.back_button.invoke()
                self.check()
                self.assertEqual(app.views.current, "セリフ")
                self.assertTrue(app.nav["セリフ"].instate(["selected"]))
                self.assertEqual(chat.api_state.get(), "off")
            disconnect.assert_not_called()
            switch.assert_not_called()
            client.assert_not_called()

    def test_llm_text_and_late_results_without_hardware(self):
        app = self.app
        chat = app.robot.conversation
        with patch("conversation.ModuleLLM") as client:
            client.return_value.models.return_value = ("qwen2.5", "whisper-tiny")
            chat.address.set("192.168.1.50")
            dialog = self.open_modes()
            client.assert_not_called()
            dialog.llm.invoke()
            end = time.monotonic() + 2
            while chat.turn is not None and time.monotonic() < end:
                chat.refresh()
                time.sleep(.01)
            self.assertEqual(chat.api_state.get(), "connected")
            self.assertTrue(chat.record_button.instate(["disabled"]))
            client.return_value.reply.return_value = "こんにちは。"
            chat.text.set("やあ")
            chat.text_button.invoke()
            end = time.monotonic() + 2
            while chat.turn is not None and time.monotonic() < end:
                chat.refresh()
                time.sleep(.01)
            self.assertEqual(chat.history, (("やあ", "こんにちは。"),))
            with patch.object(chat, "run_background"):
                chat.text.set("もう一度")
                chat.text_button.invoke()
                token = chat.turn
                app.nav["首の操作"].invoke()
                self.assertTrue(token.is_set())
                chat.results.put((token, "answer", "遅れて届いた返事"))
                chat.refresh()
                self.assertNotIn("遅れて届いた返事", chat.transcript.get("1.0", "end"))
                self.assertEqual(chat.api_state.get(), "off")

    def test_llm_failure_stays_local_and_can_retry(self):
        from module_llm import ModuleLLMConnectionError
        app = self.app
        chat = app.robot.conversation
        self.open_modes().llm.invoke()
        chat.address.set("192.168.1.50")
        with patch("conversation.ModuleLLM") as client:
            client.return_value.models.side_effect = [ModuleLLMConnectionError("未接続"), ("qwen",)]
            for expected in ("failed", "connected"):
                chat.check_button.invoke()
                end = time.monotonic() + 2
                while chat.turn is not None and time.monotonic() < end:
                    chat.refresh()
                    time.sleep(.01)
                self.assertEqual(chat.api_state.get(), expected)
                self.assertEqual(app.views.current, "Module LLM")
                self.assertIsNone(app.robot.session)
            self.assertEqual(client.return_value.models.call_count, 2)
        chat.back_button.invoke()
        self.assertEqual(app.views.current, "ホーム")
        self.assertEqual(chat.api_state.get(), "off")

    def test_llm_mode_exit_preserves_usb_camera_and_cancels_recording(self):
        app = self.app
        robot = app.robot
        app.port.set("COM3")
        chat = robot.conversation
        session = Mock(port="COM3")
        import queue
        session.results = queue.SimpleQueue()
        with patch.object(robot, "session", session), patch.object(robot, "ready", True), \
             patch.object(robot, "camera_started", 1.0), patch.object(robot, "camera_waiting", True), \
             patch.object(robot, "refresh"), patch("conversation.ModuleLLM"):
            self.open_modes().llm.invoke()
            chat.address.set("192.168.1.50")
            chat.update_models(("qwen2.5", "whisper-tiny"))
            self.assertTrue(chat.record_button.instate(["!disabled"]))
            chat.record_button.invoke()
            token = chat.turn
            session.submit.assert_called_once_with("conversation-mic", token, chat.finish_recording)
            dialog = self.open_modes()
            self.assertTrue(dialog.llm.instate(["selected"]))
            dialog.ok.set(True)
            dialog.refresh()
            self.assertTrue(dialog.walk.instate(["disabled"]))
            dialog.llm.invoke()
            self.assertIs(chat.turn, token)
            self.assertFalse(token.is_set())
            self.open_modes().buttons["normal"].invoke()
            self.assertTrue(token.is_set())
            self.assertEqual(app.views.current, "ホーム")
            self.assertEqual(chat.api_state.get(), "off")
            self.assertEqual(robot.camera_started, 1.0)
            self.assertIs(robot.session, session)
            session.close.assert_not_called()

    def test_llm_does_not_interrupt_walk_or_boot_switch(self):
        app = self.app
        walk = app.robot.walk
        with patch.object(walk, "link", Mock()):
            dialog = self.open_modes()
            self.assertTrue(dialog.llm.instate(["disabled"]))
            dialog.llm.invoke()
            self.assertEqual(app.views.current, "ホーム")
            dialog.close()
        dialog = self.open_modes()
        dialog.running = True
        dialog.select_mode("llm")
        self.assertEqual(app.views.current, "ホーム")
        dialog.running = False
        dialog.close()

    def test_neck_home_button(self):
        self.app.nav["首の操作"].invoke()
        self.check()
        robot = self.app.robot
        button = robot.neck_buttons[0]
        self.assertIn("+15°", button.cget("text"))
        robot.ready = robot.neck_available = True
        robot.enable_controls()
        with patch.object(robot, "send") as send:
            robot.calibrated = False
            button.invoke()
            send.assert_not_called()
            robot.calibrated = True
            for feedback, confirm in [(True, 2), (False, 1)]:
                robot.neck_feedback = feedback
                robot.position = (9, 6)
                button.invoke()
                send.assert_called_once_with("home", f"NECK:0,15,{confirm}", "neck_reached")
                self.assertEqual(robot.position, (0, 15))
                robot.handle_reply("home", {"status": "ok", "neck_reached": True})
                self.assertEqual(robot.position, (0, 15))
                self.assertIn("+15°", robot.state.get())
                send.reset_mock()
            robot.handle_reply("home", {"status": "error", "error": "home position not reached"})
            self.assertIn("届かなかった", robot.state.get())
        robot.ready = False

    def test_dance_preview_and_stop(self):
        self.app.nav["ダンス"].invoke()
        self.check()
        panel = self.app.robot.dance
        self.assertEqual(panel.length.get(), "30秒")
        panel.length.set("停止まで")
        panel.demo_button.invoke()
        self.assertTrue(panel.demo)
        self.assertTrue(panel.length.instate(["disabled"]))
        start = panel.started
        for i, button in enumerate(panel.level_buttons):
            button.invoke()
            panel.refresh(start + 20 * (i + 1))
            self.assertIn(button.cget("text"), panel.badge.get())
            self.assertTrue(8 <= panel.target <= 24)
            self.assertFalse(panel.job)
        panel.stop_button.invoke()
        self.check()
        self.assertFalse(panel.demo)
        self.assertIsNone(self.app.robot.session)
        self.assertTrue(panel.length.instate(["readonly", "!disabled"]))

    def test_camera_switch_keeps_current_page(self):
        app=self.app
        robot=app.robot
        self.check()
        robot.ready=robot.camera_available=True
        robot.update_camera_controls()
        app.update_camera_button()
        app.nav["表情・音量"].invoke()
        self.check()
        app.camera_button.invoke()
        self.check()
        self.assertIsNotNone(robot.camera_started)
        self.assertIsNone(robot.follow_started)
        self.assertEqual(app.views.current,"表情・音量")
        robot.camera_button.invoke()
        self.check()
        self.assertIsNone(robot.camera_started)
        self.assertEqual(app.views.current,"表情・音量")
        robot.ready=robot.camera_available=False

class Logic(unittest.TestCase):
    def test_follow(self):
        for speed in range(1,6):
            self.assertEqual(follow_target((0,0),(.02,-.01),speed=speed),(0,0))
            for x,y in [(1,0),(-1,0),(0,1),(0,-1),(.8,.7)]:
                a,b=follow_target((0,0),(x,y),speed=speed)
                self.assertGreater(a*x+b*y,0)
                a,b=follow_target((99,-29),(x,y),speed=speed)
                self.assertTrue(abs(a)<=100 and abs(b)<=30)

    def test_local_module_responses(self):
        service=ModuleLLM("192.168.1.10")
        with patch.object(service,"request",side_effect=[
                {"data":[{"id":"asr"},{"id":"chat"}]}, {"text":"こんにちは"},
                {"choices":[{"message":{"content":"やあ"}}]}]) as stub:
            self.assertEqual(service.models(),("asr","chat"))
            self.assertEqual(service.transcribe("asr",b"test"),"こんにちは")
            self.assertEqual(service.reply("chat","こんにちは",()),"やあ")
            self.assertEqual(stub.call_count,3)

if __name__=="__main__":
    unittest.main()
