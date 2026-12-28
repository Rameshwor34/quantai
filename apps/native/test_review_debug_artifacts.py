from __future__ import annotations

import hashlib
import io
import stat
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path

from PIL import Image
from review_debug_artifacts import (
    check_compiled_policy_receipt,
    mobile_pixels,
    pinned_zip,
    read_json,
    read_png,
    windows_pixels,
)


class ArtifactReviewTests(unittest.TestCase):
    def test_exact_zip_pin_and_bounded_json(self):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/"test.zip"
            raw=b'{"value":1}'
            with zipfile.ZipFile(p,"w") as z:
                z.writestr("receipt.json",raw)
            pin=hashlib.sha256(p.read_bytes()).hexdigest()
            with pinned_zip(p,pin) as z:
                value,digest=read_json(z,"receipt.json")
                self.assertEqual(value,{"value":1})
                self.assertEqual(digest,hashlib.sha256(raw).hexdigest())
            with self.assertRaises(ValueError):
                pinned_zip(p,"0"*64)

    def test_archive_paths_and_duplicate_entries_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/"test.zip"
            for name in ("../outside","/absolute","a/../b","a\\b","a//b","dir/"):
                with self.subTest(name=name):
                    with zipfile.ZipFile(p,"w") as z:
                        z.writestr(name,b"x")
                    with self.assertRaises(ValueError):
                        pinned_zip(p,hashlib.sha256(p.read_bytes()).hexdigest())
            with warnings.catch_warnings():
                warnings.simplefilter("ignore",UserWarning)
                with zipfile.ZipFile(p,"w") as z:
                    z.writestr("duplicate",b"a")
                    z.writestr("duplicate",b"b")
            with self.assertRaises(ValueError):
                pinned_zip(p,hashlib.sha256(p.read_bytes()).hexdigest())
            with zipfile.ZipFile(p,"w") as z:
                info=zipfile.ZipInfo("link")
                info.create_system=3
                info.external_attr=(stat.S_IFLNK|0o777)<<16
                z.writestr(info,b"../outside")
            with self.assertRaises(ValueError):
                pinned_zip(p,hashlib.sha256(p.read_bytes()).hexdigest())

    def test_duplicate_json_and_nonfinite_values_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/"test.zip"
            for raw in (b'{"value":1,"value":2}',b'{"value":NaN}',b'[]'):
                with self.subTest(raw=raw):
                    with zipfile.ZipFile(p,"w") as z:
                        z.writestr("receipt.json",raw)
                    with pinned_zip(p,hashlib.sha256(p.read_bytes()).hexdigest()) as z,self.assertRaises(ValueError):
                        read_json(z,"receipt.json")

    def test_compiled_metadata_claim_consistency_is_not_binary_reparse(self):
        app_id="org.quantai.research.preview"
        launcher={"type":"activity","name":app_id+".MainActivity","exported":True}
        provider={"type":"provider","name":app_id+".Provider","exported":False}
        android={"binary_manifest_sha256":"a"*64,"decoded_manifest_sha256":"b"*64,"decoder_launcher_sha256":"c"*64,
                 "package":app_id,"min_sdk":26,"target_sdk":37,
                 "permissions":["android.permission.INTERNET",app_id+".DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION"],
                 "self_receiver_permission_protection":"signature","backup_allowed":False,"cleartext_allowed":False,
                 "component_inventory":[launcher,provider],"exported_components":[launcher]}
        ios={"info_plist_sha256":"d"*64,"bundle_identifier":app_id,"display_name":"QuantAI Research",
             "platform":"iPhoneSimulator","usage_description_keys":[],"transport_security_exceptions":False,
             "background_modes":[],"custom_url_types":[],"file_sharing":False,"opening_documents_in_place":False}
        pe={"machine":"x86_64","optional_header":"PE32+","dll_characteristics_hex":"0x0160",
            "dynamic_base":True,"nx_compatible":True,"high_entropy_va":True,"guard_cf_flag":False}
        for platform,value in (("android",android),("ios",ios),("windows",pe)):
            self.assertEqual(check_compiled_policy_receipt(platform,value),
                             {"consistent_with_declared_gate":True,"binary_metadata_independently_reparsed":False})
        for platform,value in (("android",{**android,"cleartext_allowed":True}),
                               ("android",{**android,"exported_components":[launcher,provider]}),
                               ("ios",{**ios,"transport_security_exceptions":True}),
                               ("windows",{**pe,"nx_compatible":False}),
                               ("windows",{**pe,"dll_characteristics_hex":"0x0040"})):
            with self.subTest(platform=platform),self.assertRaises(ValueError):
                check_compiled_policy_receipt(platform,value)

    def test_image_pin_dimensions_and_nonblank_gate(self):
        image=Image.new("RGB",(320,480),(5,9,12))
        b=io.BytesIO()
        image.save(b,format="PNG")
        raw=b.getvalue()
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/"test.zip"
            with zipfile.ZipFile(p,"w") as z:
                z.writestr("screen.png",raw)
            with pinned_zip(p,hashlib.sha256(p.read_bytes()).hexdigest()) as z:
                parsed=read_png(z,"screen.png",hashlib.sha256(raw).hexdigest(),[320,480])
                self.assertFalse(mobile_pixels(parsed)["visible_content_pixels"])
                self.assertEqual(windows_pixels(parsed)["sampled_distinct_colors"],1)
                with self.assertRaises(ValueError):
                    read_png(z,"screen.png","0"*64,[320,480])
                with self.assertRaises(ValueError):
                    read_png(z,"screen.png",hashlib.sha256(raw).hexdigest(),[321,480])


if __name__=="__main__":
    unittest.main()
