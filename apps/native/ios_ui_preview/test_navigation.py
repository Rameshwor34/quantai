from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree

from patch_project import APP, NAME, PROJECT, TARGET, patch_project, scheme_xml
from PIL import Image, ImageDraw
from run_navigation import LABELS, exact_test_passed, screenshot_evidence, summary_passed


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


if __name__=="__main__":
    unittest.main()
