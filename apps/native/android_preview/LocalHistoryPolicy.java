package org.quantai.research.preview;

import java.net.URI;

/** Only the known bundled localhost origin can take part in native WebView history. */
final class LocalHistoryPolicy {
    private LocalHistoryPolicy() {}

    private static int effectivePort(URI uri) {
        if (uri.getPort() != -1) return uri.getPort();
        return "https".equals(uri.getScheme()) ? 443 : 80;
    }

    static boolean sameOrigin(String appUrl, String candidate) {
        if (appUrl == null || candidate == null) return false;
        try {
            URI app = URI.create(appUrl);
            URI other = URI.create(candidate);
            String scheme = app.getScheme();
            return ("https".equals(scheme) || "http".equals(scheme))
                    && "localhost".equals(app.getHost())
                    && app.getRawUserInfo() == null && !app.isOpaque()
                    && scheme.equals(other.getScheme())
                    && "localhost".equals(other.getHost())
                    && other.getRawUserInfo() == null && !other.isOpaque()
                    && effectivePort(app) == effectivePort(other);
        } catch (IllegalArgumentException error) {
            return false;
        }
    }

    static boolean canGoBack(String appUrl, String current, String previous) {
        return sameOrigin(appUrl, current) && sameOrigin(appUrl, previous);
    }
}
