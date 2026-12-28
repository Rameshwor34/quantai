from __future__ import annotations

import signal
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from xml.etree import ElementTree

from patch_project import APP, NAME, PROJECT, TARGET, patch_project, scheme_xml
from PIL import Image, ImageDraw
from run_navigation import LABELS, exact_test_passed, screenshot_evidence, summary_passed, xcode


class PreviewProjectCases(unittest.TestCase):
    def fixture(self):
        # Minimal project shape for anchoring/overwrite negative controls;
        # actual upstream 9.2.1 SPM project is independently checked separately.
        return f'''{{
objectVersion = 60;
objects = {{
/* App uses CapApp-SPM */
504EC3061FED79650016851F /* App */,
504EC3041FED79650016851F /* App.app */,
{APP} /* App */,
TargetAttributes = {{
}};
PRODUCT_BUNDLE_IDENTIFIER = org.quantai.research.preview;
PRODUCT_BUNDLE_IDENTIFIER = org.quantai.research.preview;
\t}};
\trootObject = {PROJECT} /* Project object */;
}}'''

    def test_isolated_test_target_and_scheme_anchored_to_app(self):
        original=self.fixture()
        generated=patch_project(original)
        self.assertIn("com.apple.product-type.bundle.ui-testing",generated)
        self.assertIn("TEST_TARGET_NAME = App;",generated)
        self.assertEqual(generated.count("PRODUCT_BUNDLE_IDENTIFIER = org.quantai.research.preview;"),2)
        self.assertEqual(generated.count(f"{TARGET} ="),2)  # target object plus attribute record
        root=ElementTree.fromstring(scheme_xml())
        entries=root.findall("./TestAction/Testables/TestableReference/BuildableReference")
        self.assertEqual(len(entries),1)
        self.assertEqual(entries[0].attrib["BlueprintIdentifier"],TARGET)
        self.assertEqual(entries[0].attrib["BuildableName"],NAME+".xctest")
        self.assertEqual(root.find("./TestAction/MacroExpansion/BuildableReference").attrib["BlueprintIdentifier"],APP)
        for invalid in (generated,original.replace("CapApp-SPM","CocoaPods"),
                        original.replace("org.quantai.research.preview","other.application"),
                        original.replace("/* App.app */,","/* Other.app */,")):
            with self.assertRaises(ValueError):
                patch_project(invalid)


class PreviewReceiptCases(unittest.TestCase):
    def test_exact_single_named_test_no_skips_or_unrelated_pass(self):
        summary={"totalTestCount":1,"passedTests":1,"failedTests":0,"skippedTests":0}
        self.assertTrue(summary_passed(summary))
        for changed in ({"skippedTests":1},{"passedTests":True},{"totalTestCount":2}):
            self.assertFalse(summary_passed({**summary,**changed}))
        node={"nodeIdentifier":"PreviewNavigationTests/testLocalNavigationAndResults()","result":"Passed"}
        self.assertTrue(exact_test_passed({"testNodes":[node]}))
        self.assertFalse(exact_test_passed({"testNodes":[{**node,"result":"Skipped"}]}))
        self.assertFalse(exact_test_passed({"testNodes":[node,node]}))
        self.assertFalse(exact_test_passed({"testNodes":[{**node,"nodeIdentifier":"UnrelatedTest"}]}))

    def test_xcode_timeout_keeps_failure_and_requests_owned_interrupt(self):
        args=["xcodebuild","test-without-building"]
        process=MagicMock()
        process.__enter__.return_value=process
        process.poll.return_value=None
        process.returncode=0
        process.wait.side_effect=[subprocess.TimeoutExpired(args,1200),0]
        with patch("run_navigation.subprocess.Popen",return_value=process):
            with self.assertRaisesRegex(RuntimeError,"exceeded 1200s"):
                xcode(args,1200)
        process.send_signal.assert_called_once_with(signal.SIGINT)
        process.kill.assert_not_called()

    def test_xcode_timeout_grace_expiry_kills_only_owned_process(self):
        args=["xcodebuild","test-without-building"]
        process=MagicMock()
        process.__enter__.return_value=process
        process.poll.return_value=None
        process.returncode=-9
        process.wait.side_effect=[subprocess.TimeoutExpired(args,1200),
                                  subprocess.TimeoutExpired(args,45),-9]
        with patch("run_navigation.subprocess.Popen",return_value=process):
            with self.assertRaisesRegex(RuntimeError,"final exit=-9"):
                xcode(args,1200)
        process.send_signal.assert_called_once_with(signal.SIGINT)
        process.kill.assert_called_once()

    def test_xcode_success_does_not_interrupt(self):
        process=MagicMock()
        process.__enter__.return_value=process
        process.wait.return_value=0
        with patch("run_navigation.subprocess.Popen",return_value=process):
            xcode(["xcodebuild","build-for-testing"],480)
        process.send_signal.assert_not_called()
        process.kill.assert_not_called()

    def test_screenshot_admission_rejects_flat_duplicate_and_traversing_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            source=root/"attachments"
            out=root/"safe"
            source.mkdir()
            out.mkdir()
            image=Image.new("RGB",(360,640),(5,9,12))
            draw=ImageDraw.Draw(image)
            for i in range(20):
                draw.rectangle((30,100+i*18,300,105+i*18),
                               fill=(min(255,35+i*11),min(255,70+i*8),min(255,90+i*7)))
            manifest=[]
            for n,label in enumerate(LABELS):
                name=f"result-{n}.png"
                image.save(source/name)
                manifest.append({"suggestedHumanReadableName":f"quantai-native-{label}.png","exportedFileName":name})
            evidence=screenshot_evidence(manifest,source,out)
            self.assertEqual([r["screen"] for r in evidence],list(LABELS))
            self.assertTrue(all(r["quality"]["visible_content_pixels"] for r in evidence))
            self.assertEqual(len(screenshot_evidence(manifest[:3],source,out)),3)
            for invalid in (manifest+[manifest[0]],
                            [{**manifest[0],"exportedFileName":"../safe/native-ios-ui-home.png"}]):
                with self.assertRaises(ValueError):
                    screenshot_evidence(invalid,source,out)
            Image.new("RGB",(360,640),(0,0,0)).save(source/manifest[0]["exportedFileName"])
            with self.assertRaises(ValueError):
                screenshot_evidence(manifest[:1],source,out)


    def test_lookup_failure_is_retained_separately_and_not_a_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            source=root/"attachments"
            out=root/"safe"
            source.mkdir()
            out.mkdir()
            Image.new("RGB",(360,640),(0,0,0)).save(source/"failure.png")
            manifest=[{"suggestedHumanReadableName":"quantai-native-lookup-failure.png",
                       "exportedFileName":"failure.png"}]
            self.assertEqual(screenshot_evidence(manifest,source,out),[])
            result=screenshot_evidence(manifest,source,out,diagnostic=True)
            self.assertEqual([x["screen"] for x in result],["lookup-failure"])
            self.assertFalse(result[0]["quality"]["visible_content_pixels"])
            self.assertTrue((out/"native-ios-ui-lookup-failure.png").is_file())
            with self.assertRaises(ValueError):
                screenshot_evidence(manifest*2,source,out,diagnostic=True)


if __name__=="__main__":
    unittest.main()
