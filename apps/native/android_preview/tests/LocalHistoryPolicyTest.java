package org.quantai.research.preview;

/** Runs using only the Java compiler, before the real Android SDK compilation. */
public final class LocalHistoryPolicyTest {
    private static int checks;
    private static void expect(boolean test, String name) {
        if (!test) throw new AssertionError(name);
        checks++;
    }
    public static void main(String[] args) {
        String local = "https://localhost";
        expect(LocalHistoryPolicy.sameOrigin(local, "https://localhost/demo-tour/"), "local route");
        expect(LocalHistoryPolicy.sameOrigin(local, "https://localhost:443/project-launcher/"), "effective HTTPS port");
        expect(LocalHistoryPolicy.sameOrigin("http://localhost", "http://localhost:80/"), "effective HTTP port");
        expect(!LocalHistoryPolicy.sameOrigin(local, "http://localhost/"), "scheme mismatch");
        expect(!LocalHistoryPolicy.sameOrigin(local, "https://localhost:444/"), "port mismatch");
        expect(!LocalHistoryPolicy.sameOrigin(local, "https://localhost.example.invalid/"), "look-alike host");
        expect(!LocalHistoryPolicy.sameOrigin(local, "https://user@localhost/"), "userinfo");
        expect(!LocalHistoryPolicy.sameOrigin(local, "about:blank"), "blank history");
        expect(!LocalHistoryPolicy.sameOrigin(local, "file:///android_asset/public/index.html"), "file scheme");
        expect(!LocalHistoryPolicy.sameOrigin(local, "https://[broken"), "malformed URI");
        expect(!LocalHistoryPolicy.sameOrigin(local, null), "absent page");
        expect(!LocalHistoryPolicy.sameOrigin("https://example.invalid", "https://example.invalid/"), "nonlocal base");
        expect(LocalHistoryPolicy.canGoBack(local, "https://localhost/demo-tour/", "https://localhost/"), "ordinary local Back");
        expect(!LocalHistoryPolicy.canGoBack(local, "https://localhost/demo-tour/", "https://example.invalid/"), "remote previous page");
        expect(!LocalHistoryPolicy.canGoBack(local, "https://example.invalid/", "https://localhost/"), "remote current page");
        System.out.println("Local history policy: " + checks + " checks passed");
    }
}
