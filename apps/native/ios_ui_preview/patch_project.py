"""Add one test-only target to the fresh Capacitor 9.2.1 SPM Xcode scaffold."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

HERE=Path(__file__).resolve().parent
APP="504EC3031FED79650016851F"
PROJECT="504EC2FC1FED79650016851F"
PREFIX="FA119A0000000000000000"
GROUP,FILE,BUILD,PRODUCT,SOURCES,FRAMEWORKS,RESOURCES,TARGET,PROXY,DEP,CONFIGS,DEBUG,RELEASE=(
    f"{PREFIX}{n:02X}" for n in range(1,14)
)
NAME="QuantAIUITests"
SCHEME="QuantAI-UI-Preview"


def insert_once(text,anchor,replacement):
    if text.count(anchor)!=1:
        raise ValueError(f"unexpected pinned Xcode scaffold anchor: {anchor.strip()[:70]}")
    return text.replace(anchor,replacement,1)


def patch_project(text):
    # Generated project only: exact upstream object identity, SPM layout,
    # and known app target; refuse an existing test target or collisions.
    if 'objectVersion = 60;' not in text or 'CapApp-SPM' not in text or PREFIX in text or NAME in text:
        raise ValueError("not the fresh reviewed Capacitor SPM project")
    if text.count('PRODUCT_BUNDLE_IDENTIFIER = org.quantai.research.preview;')!=2:
        raise ValueError("unexpected app bundle identity")
    text=insert_once(text,'504EC3061FED79650016851F /* App */,',
                     f'504EC3061FED79650016851F /* App */,\n\t\t\t\t{GROUP} /* {NAME} */,')
    text=insert_once(text,'504EC3041FED79650016851F /* App.app */,',
                     f'504EC3041FED79650016851F /* App.app */,\n\t\t\t\t{PRODUCT} /* {NAME}.xctest */,')
    text=insert_once(text,f'{APP} /* App */,',f'{APP} /* App */,\n\t\t\t\t{TARGET} /* {NAME} */,')
    text=insert_once(text,'TargetAttributes = {',f'TargetAttributes = {{\n\t\t\t\t\t{TARGET} = {{ TestTargetID = {APP}; }};')
    # OpenStep objects dictionary order is immaterial. All new references
    # are isolated test-target objects; production app build phases unchanged.
    def config(name):
        return f'''{{
        isa = XCBuildConfiguration;
        buildSettings = {{
            CLANG_ENABLE_MODULES = YES;
            CODE_SIGN_STYLE = Automatic;
            GENERATE_INFOPLIST_FILE = YES;
            IPHONEOS_DEPLOYMENT_TARGET = 16.0;
            LD_RUNPATH_SEARCH_PATHS = ("$(inherited)", "@executable_path/Frameworks", "@loader_path/Frameworks");
            PRODUCT_BUNDLE_IDENTIFIER = org.quantai.research.preview.uitests;
            PRODUCT_NAME = "$(TARGET_NAME)";
            SDKROOT = iphoneos;
            SUPPORTED_PLATFORMS = iphonesimulator;
            SWIFT_VERSION = 5.0;
            TARGETED_DEVICE_FAMILY = "1,2";
            TEST_TARGET_NAME = App;
        }};
        name = {name};
    }}'''
    objects=f'''
/* Begin QuantAI isolated preview UI test objects */
    {GROUP} = {{ isa = PBXGroup; children = ({FILE},); path = {NAME}; sourceTree = "<group>"; }};
    {FILE} = {{ isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = PreviewNavigationTests.swift; sourceTree = "<group>"; }};
    {BUILD} = {{ isa = PBXBuildFile; fileRef = {FILE}; }};
    {PRODUCT} = {{ isa = PBXFileReference; explicitFileType = wrapper.cfbundle; includeInIndex = 0; path = {NAME}.xctest; sourceTree = BUILT_PRODUCTS_DIR; }};
    {SOURCES} = {{ isa = PBXSourcesBuildPhase; buildActionMask = 2147483647; files = ({BUILD},); runOnlyForDeploymentPostprocessing = 0; }};
    {FRAMEWORKS} = {{ isa = PBXFrameworksBuildPhase; buildActionMask = 2147483647; files = (); runOnlyForDeploymentPostprocessing = 0; }};
    {RESOURCES} = {{ isa = PBXResourcesBuildPhase; buildActionMask = 2147483647; files = (); runOnlyForDeploymentPostprocessing = 0; }};
    {TARGET} = {{
        isa = PBXNativeTarget;
        buildConfigurationList = {CONFIGS};
        buildPhases = ({SOURCES}, {FRAMEWORKS}, {RESOURCES},);
        buildRules = ();
        dependencies = ({DEP},);
        name = {NAME};
        productName = {NAME};
        productReference = {PRODUCT};
        productType = "com.apple.product-type.bundle.ui-testing";
    }};
    {PROXY} = {{ isa = PBXContainerItemProxy; containerPortal = {PROJECT}; proxyType = 1; remoteGlobalIDString = {APP}; remoteInfo = App; }};
    {DEP} = {{ isa = PBXTargetDependency; target = {APP}; targetProxy = {PROXY}; }};
    {CONFIGS} = {{ isa = XCConfigurationList; buildConfigurations = ({DEBUG}, {RELEASE},); defaultConfigurationIsVisible = 0; defaultConfigurationName = Debug; }};
    {DEBUG} = {config("Debug")};
    {RELEASE} = {config("Release")};
/* End QuantAI isolated preview UI test objects */
'''
    anchor=f'\t}};\n\trootObject = {PROJECT} /* Project object */;'
    return insert_once(text,anchor,objects+anchor)


def scheme_xml():
    def ref(identity,name,product):
        return f'<BuildableReference BuildableIdentifier="primary" BlueprintIdentifier="{identity}" BuildableName="{product}" BlueprintName="{name}" ReferencedContainer="container:App.xcodeproj"/>'
    app=ref(APP,"App","App.app")
    test=ref(TARGET,NAME,NAME+".xctest")
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<Scheme LastUpgradeVersion="2700" version="1.7">
  <BuildAction parallelizeBuildables="NO" buildImplicitDependencies="YES">
    <BuildActionEntries>
      <BuildActionEntry buildForTesting="YES" buildForRunning="NO" buildForProfiling="NO" buildForArchiving="NO" buildForAnalyzing="NO">{app}</BuildActionEntry>
      <BuildActionEntry buildForTesting="YES" buildForRunning="NO" buildForProfiling="NO" buildForArchiving="NO" buildForAnalyzing="NO">{test}</BuildActionEntry>
    </BuildActionEntries>
  </BuildAction>
  <TestAction buildConfiguration="Debug" selectedDebuggerIdentifier="Xcode.DebuggerFoundation.Debugger.LLDB" selectedLauncherIdentifier="Xcode.DebuggerFoundation.Launcher.LLDB" shouldUseLaunchSchemeArgsEnv="YES">
    <Testables><TestableReference skipped="NO" parallelizable="NO">{test}</TestableReference></Testables>
    <MacroExpansion>{app}</MacroExpansion>
  </TestAction>
</Scheme>
'''


def install(project):
    if project.name!="App.xcodeproj" or not project.is_dir() or project.is_symlink():
        raise ValueError("expected newly generated App.xcodeproj")
    pbx=project/"project.pbxproj"
    test_dir=project.parent/NAME
    scheme=project/"xcshareddata"/"xcschemes"/(SCHEME+".xcscheme")
    if not pbx.is_file() or pbx.is_symlink() or test_dir.exists() or scheme.exists():
        raise ValueError("refusing existing or unexpected preview test files")
    original=pbx.read_text(encoding="utf-8")
    updated=patch_project(original)
    source=HERE/"PreviewNavigationTests.swift"
    test_dir.mkdir()
    (test_dir/source.name).write_bytes(source.read_bytes())
    scheme.parent.mkdir(parents=True,exist_ok=True)
    scheme.write_text(scheme_xml(),encoding="utf-8")
    pbx.write_text(updated,encoding="utf-8")
    return {"original_project_sha256":hashlib.sha256(original.encode()).hexdigest(),
            "test_project_sha256":hashlib.sha256(updated.encode()).hexdigest(),
            "test_source_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),
            "scheme_sha256":hashlib.sha256(scheme.read_bytes()).hexdigest()}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project",type=Path,required=True)
    args=p.parse_args()
    import json
    print(json.dumps(install(args.project),sort_keys=True))


if __name__=="__main__":
    main()
