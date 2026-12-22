"""Offline tests only. This file never opens a port or sends a command to a device."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import mode_switch as m


class Memory:
    def __init__(self, images):
        self.data = bytearray(b"\xff"*m.TOTAL)
        self.writes = []
        self.data[m.OTA:m.OTA+m.SECTOR] = m.sector(1)
        self.data[m.OTA+m.SECTOR:m.OTA+m.SECTOR+4] = bytes(4)
        self.data[m.APPS[0]:m.APPS[0]+len(images[0])] = images[0]

    def read(self, addr, size):
        return bytes(self.data[addr:addr+size])

    def write(self, addr, data):
        self.writes.append((addr,len(data)))
        self.data[addr:addr+len(data)] = data

    def matches(self, addr, data):
        return self.read(addr,len(data)) == data


class Selection(unittest.TestCase):
    def setUp(self):
        self.images = (b"strider"*1024,b"normal"*1024)
        self.flash = Memory(self.images)
        self.cfg = dict(layout=m.sha(self.flash.read(0,0x9000)), device="mock",
                        original_slot=m.sha(self.flash.read(m.APPS[1],m.SLOT)),
                        original_ota=m.sha(self.flash.read(m.OTA,2*m.SECTOR)))
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.dest = Path(root.name)

    def run_mode(self, target="normal", install=True):
        return m.change(self.flash,self.cfg,self.images,target,install,self.dest,lambda _:None)

    def test_switch_twice_preserves_active_image_and_settings(self):
        before = bytes(self.flash.data)
        self.assertEqual(self.run_mode(),2)
        self.assertEqual(next(self.dest.glob("*/full-flash.bin")).read_bytes(),before)
        self.assertEqual(self.run_mode("normal",False),2)
        self.assertEqual(self.run_mode("walk",False),3)
        self.assertEqual(self.run_mode("normal",False),4)
        self.assertEqual(self.flash.writes, [(0x650000,len(self.images[1])),(0xf000,4096),
                                            (0xe000,4096),(0xf000,4096)])
        for start,end in [(0,m.OTA),(m.APPS[0],m.APPS[1]),(m.APPS[1]+len(self.images[1]),m.TOTAL)]:
            self.assertEqual(before[start:end],self.flash.data[start:end])

    def test_block_unexpected_layout_application_and_ota(self):
        for address in (0,0x8000,m.OTA+28,m.APPS[0],m.APPS[1]+100):
            self.flash.data[address] ^= 1
            with self.assertRaises(m.ModeError):
                self.run_mode()
            self.flash.data[address] ^= 1
        self.assertEqual(self.flash.writes,[])

    def test_no_install_by_default_or_after_backup_failure(self):
        with self.assertRaises(m.ModeError):
            self.run_mode(install=False)
        with patch.object(m, "save_exclusive", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.run_mode()
        self.assertEqual(self.flash.writes,[])

    def test_corrupt_upload_does_not_select_broken_app(self):
        real_write = self.flash.write
        def corrupt(addr,data):
            real_write(addr,data)
            self.flash.data[addr] ^= 1
        self.flash.write = corrupt
        with self.assertRaises(m.ModeError):
            self.run_mode()
        self.assertEqual(self.flash.writes,[(0x650000,len(self.images[1]))])
        self.assertEqual(m.selection(self.flash.read(m.OTA,8192)),1)

    def test_invalid_pages(self):
        self.assertEqual(m.sector(1)[28:32].hex(),"9a984347")
        for first,second in ((1,4),(2,1),(1,1),(3,8)):
            with self.assertRaises(m.ModeError):
                m.selection(m.sector(first)+m.sector(second))

    def test_boundaries(self):
        dev = m.Flash(None,None)
        for addr in (0,0x8000,0x9000,m.APPS[0],m.APPS[1]-m.SECTOR):
            with self.assertRaises(m.ModeError):
                dev.write(addr,bytes(m.SECTOR))


if __name__ == "__main__":
    unittest.main()
