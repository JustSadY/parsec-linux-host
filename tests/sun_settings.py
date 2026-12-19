import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"unified"))
import sun_settings as sun


class Settings(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.path=self.folder/"sunshine.conf"
        self.original=b"# test\r\nlocale = tr\r\ncustom_option = 991\r\nnvenc_preset = 4  # existing\r\n"
        self.path.write_bytes(self.original)
        self.data=sun.process(self.folder,{})

    def save(self, changes, action="save"):
        self.data=sun.process(self.folder,dict(action=action,changes=changes,revision=self.data["revision"]))
        return self.data

    def test_schema(self):
        self.assertEqual(len(self.data["groups"]),13)
        self.assertEqual(len(self.data["rows"]),103)
        self.assertEqual(set(sun.FIELDS),{k for group in sun.TABS for k in group['options']})
        for row in self.data["rows"]:
            self.assertLessEqual(len(row["choices"]),24)
            self.assertEqual(len(row["choices"]),len(row["labels"]))
            if row["locked"]:
                with self.assertRaises(ValueError):
                    sun.validate(row["key"],row["default"])
            else:
                for item in row["choices"] or [row["default"]]:
                    self.assertEqual(sun.validate(row["key"],item),item)

    def test_unknown_and_comments_preserved(self):
        self.save(dict(nvenc_preset="6",port="48989"))
        self.assertEqual(self.path.read_bytes(),self.original.replace(b"4 ",b"6 ")+b"port = 48989\r\n")
        self.assertEqual(self.path.stat().st_mode&0o777,0o600)
        self.save({},"restore")
        self.assertEqual(self.path.read_bytes(),self.original)

    def test_survive_noop_and_reset(self):
        self.save({})
        self.assertFalse(self.data["backup"])
        self.save(dict(nvenc_preset="1"))
        self.assertNotIn(b"nvenc_preset",self.path.read_bytes())
        self.assertIn(b"# existing",self.path.read_bytes())

    def test_reject_invalid(self):
        bad=[("sunshine_name","a\nupnp = enabled"),("controller","yes"),("port","1028"),("port","65515"),
             ("keybindings","[0xab]"),("global_prep_cmd",'[{"do":"a","elevated":true}]'),
             ("min_threads","0"),("minimum_fps_target","NaN"),("encoder","other"),("file_state","a#b"),
             ("max_stream_resolution","0x1920"),("adapter_name","/dev/null"),("nvenc_preset","9"),
             ("address_family","1"),("bind_address","foo"),("hevc_mode","2"),("unknown","1")]
        for key,value in bad:
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.save({key:value})
            self.assertEqual(self.path.read_bytes(),self.original)

    def test_stale_write(self):
        self.path.write_text("locale = de\n")
        with self.assertRaisesRegex(ValueError,"outside Parsec"):
            self.save(dict(locale="en"))
        self.assertEqual(self.path.read_text(),"locale = de\n")

    def test_lists(self):
        self.path.write_text('global_prep_cmd = [\n{"do":"test","undo":"test2"}\n]\nkeybindings = [0x10, 0xA0]\n')
        self.data=sun.process(self.folder,{})
        self.save(dict(keybindings="[0x41,0x42]",global_prep_cmd='[{"do":"demo","undo":""}]'))
        self.assertEqual(self.path.read_text(),'global_prep_cmd = [{"do":"demo","undo":""}]\nkeybindings = [0x41,0x42]\n')

    def test_visible(self):
        data=sun.process(self.folder,{"editable":True})
        self.assertEqual(len(data["rows"]),59)
        self.assertEqual(len(data["groups"]),10)
        self.assertFalse(any(r["locked"] for r in data["rows"]))
        self.assertNotIn("AMD AMF (Windows)",data["groups"])
        self.assertEqual({r["group"] for r in data["rows"]},set(range(1,11)))
        self.assertTrue(all(r["hint"]!=r["key"] for r in data["rows"]))

    def test_every_visible_setting_round_trips(self):
        data=sun.process(self.folder,{"editable":True})
        changes=dict(sunshine_name="Örnek", global_prep_cmd='[{"do":"example"}]',
                     back_button_timeout="450", keybindings="[0x41,0x42]", audio_sink="monitor",
                     adapter_name="/dev/dri/renderD128", output_name="DP-3", max_bitrate="40000",
                     max_stream_resolution="1920x1080", minimum_fps_target="30",
                     bind_address="127.0.0.1", port="48989", external_ip="192.0.2.1",
                     ping_timeout="12000", packetsize="1200", file_apps="custom_apps.json",
                     log_path="custom.log", pkey="test.key", cert="test.crt", file_state="state.json",
                     fec_percentage="25", qp="22", min_threads="3", nvenc_vbv_increase="5")
        for row in data["rows"]:
            if row["choices"]:
                changes[row["key"]]=next(v for v in row["choices"] if v!=row["value"])
            self.assertNotEqual(changes[row["key"]],row["value"])
        saved=sun.process(self.folder,dict(action="save",editable=True,revision=data["revision"],changes=changes))
        self.assertFalse(saved["validation"])
        loaded=sun.process(self.folder,{"editable":True})
        self.assertEqual({r["key"]:r["value"] for r in loaded["rows"]},changes)
        self.assertIn(b"custom_option = 991",self.path.read_bytes())
        self.assertEqual((self.folder/"sunshine.conf.before-parsec").read_bytes(),self.original)

    def test_partial_autosave(self):
        data=sun.process(self.folder,dict(action="save",editable=True,revision=self.data["revision"],
                                         changes={"port":"1","nvenc_preset":"7"}))
        self.assertIn("1029",data["validation"])
        self.assertIn("nvenc_preset = 7",self.path.read_text())
        self.assertNotIn("port =",self.path.read_text())

    def test_symlink(self):
        self.path.rename(self.folder/"original")
        self.path.symlink_to("original")
        with self.assertRaises(ValueError):
            self.save(dict(locale="en"))

if __name__=="__main__":
    unittest.main()
