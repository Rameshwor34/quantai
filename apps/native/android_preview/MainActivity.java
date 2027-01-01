package org.quantai.research.preview;

import android.graphics.Color;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.accessibility.AccessibilityEvent;
import android.view.accessibility.AccessibilityManager;
import android.webkit.WebBackForwardList;
import android.webkit.WebHistoryItem;
import android.webkit.WebView;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import androidx.activity.EdgeToEdge;
import androidx.activity.OnBackPressedCallback;
import com.getcapacitor.Bridge;
import com.getcapacitor.BridgeActivity;

/** Generated preview host: native local history and an accessible startup surface. */
public class MainActivity extends BridgeActivity {
    private static final int BACKGROUND = Color.rgb(5, 9, 12);
    private static final long READY_TIMEOUT_MS = 20000;
    // Hard-coded, local-only Boolean readiness. No text or private data leaves the WebView.
    private static final String READY_JS = "(function(){const root=document.querySelector('#content');"
            + "return document.readyState==='complete' && !!root && root.getClientRects().length>0"
            + " && root.textContent.trim().length>=20 && !root.querySelector('[data-route-state=loading]')"
            + " && !!root.querySelector('h1,h2,[data-route-state=recovery]');})()";

    private final Handler startupHandler = new Handler(Looper.getMainLooper());
    private FrameLayout startupCover;
    private TextView startupMessage;
    private Button startupRetry;
    private WebView previewWebView;
    private String previewUrl;
    private int previousAccessibility;
    private long startupGeneration;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        EdgeToEdge.enable(this);
        Bridge active = getBridge();
        if (active == null || active.getWebView() == null) return;
        previewWebView = active.getWebView();
        previewUrl = active.getAppUrl();
        previewWebView.setBackgroundColor(BACKGROUND);
        installLocalBackNavigation();
        if (LocalHistoryPolicy.sameOrigin(previewUrl, previewUrl)) showStartupCover();
    }

    private void installLocalBackNavigation() {
        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                // Let the system leave a not-yet-loaded preview rather than trapping the user.
                if (startupCover == null && previewWebView != null && previewWebView.canGoBack()) {
                    WebBackForwardList history = previewWebView.copyBackForwardList();
                    int index = history.getCurrentIndex();
                    WebHistoryItem previous = index > 0 ? history.getItemAtIndex(index - 1) : null;
                    if (previous != null && LocalHistoryPolicy.canGoBack(
                            previewUrl, previewWebView.getUrl(), previous.getUrl())) {
                        previewWebView.goBack();
                        return;
                    }
                }
                // At root or outside the admitted local history, retain normal OS Back behavior.
                setEnabled(false);
                try {
                    getOnBackPressedDispatcher().onBackPressed();
                } finally {
                    setEnabled(true);
                }
            }
        });
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private void showStartupCover() {
        startupCover = new FrameLayout(this);
        startupCover.setBackgroundColor(BACKGROUND);
        startupCover.setClickable(true);
        startupCover.setFocusable(true);
        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setGravity(Gravity.CENTER);
        panel.setPadding(dp(28), dp(24), dp(28), dp(24));
        TextView brand = new TextView(this);
        brand.setText("QuantAI");
        brand.setTextColor(Color.rgb(238, 174, 66));
        brand.setTextSize(28);
        brand.setGravity(Gravity.CENTER);
        startupMessage = new TextView(this);
        startupMessage.setTextColor(Color.rgb(215, 228, 232));
        startupMessage.setTextSize(17);
        startupMessage.setGravity(Gravity.CENTER);
        startupMessage.setPadding(0, dp(12), 0, dp(12));
        startupMessage.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        startupRetry = new Button(this);
        startupRetry.setText("Retry local workspace");
        startupRetry.setOnClickListener(view -> {
            // This action exists only while the opening screen blocks all app input.
            if (startupCover != null && LocalHistoryPolicy.sameOrigin(previewUrl, previewUrl)) {
                beginStartup(true);
            }
        });
        panel.addView(brand);
        panel.addView(startupMessage);
        panel.addView(startupRetry);
        FrameLayout.LayoutParams centered = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER);
        startupCover.addView(panel, centered);
        previousAccessibility = previewWebView.getImportantForAccessibility();
        previewWebView.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);
        addContentView(startupCover, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        beginStartup(false);
    }

    private void beginStartup(boolean reload) {
        startupHandler.removeCallbacksAndMessages(null);
        long generation = ++startupGeneration;
        startupMessage.setText("Opening local research workspace…");
        startupRetry.setVisibility(View.GONE);
        if (reload) previewWebView.loadUrl(previewUrl);
        startupHandler.postDelayed(() -> probeReady(generation), 150);
        startupHandler.postDelayed(() -> {
            if (startupCover != null && generation == startupGeneration) {
                // Invalidate a late visual callback and provide an explicit recovery action.
                startupGeneration++;
                startupHandler.removeCallbacksAndMessages(null);
                startupMessage.setText("The local workspace did not finish loading. Retry, or use Android Back to leave.");
                startupRetry.setVisibility(View.VISIBLE);
            }
        }, READY_TIMEOUT_MS);
    }

    private void probeReady(long generation) {
        if (startupCover == null || generation != startupGeneration || isFinishing()) return;
        if (!LocalHistoryPolicy.sameOrigin(previewUrl, previewWebView.getUrl())) {
            startupHandler.postDelayed(() -> probeReady(generation), 250);
            return;
        }
        previewWebView.evaluateJavascript(READY_JS, value -> {
            if (startupCover == null || generation != startupGeneration || isFinishing()) return;
            if (!"true".equals(value)) {
                startupHandler.postDelayed(() -> probeReady(generation), 250);
                return;
            }
            // Android's visual-state callback guarantees the queried DOM is ready for the next draw.
            previewWebView.postVisualStateCallback(generation, new WebView.VisualStateCallback() {
                @Override
                public void onComplete(long requestId) {
                    if (requestId == startupGeneration && startupCover != null && !isFinishing()
                            && LocalHistoryPolicy.sameOrigin(previewUrl, previewWebView.getUrl())) {
                        dismissStartup();
                    }
                }
            });
        });
    }

    private void dismissStartup() {
        startupGeneration++;
        startupHandler.removeCallbacksAndMessages(null);
        if (startupCover != null) {
            if (startupCover.getParent() instanceof ViewGroup) {
                ((ViewGroup) startupCover.getParent()).removeView(startupCover);
            }
            startupCover = null;
            previewWebView.setImportantForAccessibility(previousAccessibility);
            // The cover removed the whole WebView subtree from accessibility.
            // Announce the actual structural change when it becomes available;
            // do not move focus, change links or inject any user-visible text.
            previewWebView.post(() -> {
                AccessibilityManager manager = getSystemService(AccessibilityManager.class);
                if (!isFinishing() && !isDestroyed() && startupCover == null
                        && manager != null && manager.isEnabled() && previewWebView.isShown()) {
                    AccessibilityEvent event = AccessibilityEvent.obtain(
                            AccessibilityEvent.TYPE_WINDOW_CONTENT_CHANGED);
                    event.setContentChangeTypes(AccessibilityEvent.CONTENT_CHANGE_TYPE_SUBTREE);
                    previewWebView.sendAccessibilityEventUnchecked(event);
                }
            });
        }
    }

    @Override
    public void onDestroy() {
        startupGeneration++;
        startupHandler.removeCallbacksAndMessages(null);
        super.onDestroy();
    }
}
