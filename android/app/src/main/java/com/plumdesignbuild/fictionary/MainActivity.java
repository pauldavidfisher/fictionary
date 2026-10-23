package com.plumdesignbuild.fictionary;

import android.app.Activity;
import android.app.UiModeManager;
import android.content.Context;
import android.content.Intent;
import android.content.res.Configuration;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.KeyEvent;
import android.view.View;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/**
 * Fictionary for Android and Fire TV.
 * On a TV it opens the game's TV screen; on a phone or tablet it opens the player screen.
 * The game itself runs on the website, so game changes need no app update.
 */
public class MainActivity extends Activity {

    private static final int COBALT = Color.rgb(28, 42, 107);

    private WebView web;
    private String base;        // https://<game address>
    private String homeUrl;     // /tv on TVs, / on phones
    private boolean isTv;
    private boolean showingOffline = false;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        base = getString(R.string.game_base);
        isTv = detectTv();
        homeUrl = base + (isTv ? "/tv" : "/");

        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        if (isTv) {
            getWindow().addFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN);
        } else if (Build.VERSION.SDK_INT >= 21) {
            getWindow().setStatusBarColor(COBALT);
            getWindow().setNavigationBarColor(COBALT);
        }

        web = new WebView(this);
        web.setBackgroundColor(COBALT);
        web.setFocusable(true);
        web.setFocusableInTouchMode(true);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);           // remembers your name, room and seat
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setUserAgentString(s.getUserAgentString() + " FictionaryApp/1.1");
        web.addJavascriptInterface(new Bridge(), "FictionaryApp");

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, String url) {
                if (url.startsWith(base) || url.startsWith("about:")) return false;
                openOutside(url);               // anything else opens in the phone's browser
                return true;
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                if (url != null && url.startsWith("http")) showingOffline = false;
            }

            @SuppressWarnings("deprecation")
            @Override
            public void onReceivedError(WebView view, int errorCode, String description, String failingUrl) {
                showOffline();                  // called for the main page only
            }
        });

        setContentView(web);
        web.requestFocus();
        String linked = linkFrom(getIntent());
        if (linked != null) {
            web.loadUrl(linked);
        } else if (savedInstanceState == null || web.restoreState(savedInstanceState) == null) {
            web.loadUrl(homeUrl);
        }
    }

    /** A game link (QR code or invite) was opened while the app was already running. */
    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        String linked = linkFrom(intent);
        if (linked != null) web.loadUrl(linked);
    }

    private String linkFrom(Intent intent) {
        if (intent == null || !Intent.ACTION_VIEW.equals(intent.getAction())) return null;
        Uri data = intent.getData();
        if (data == null) return null;
        String url = data.toString();
        return url.startsWith(base) ? url : null;
    }

    private boolean detectTv() {
        UiModeManager ui = (UiModeManager) getSystemService(Context.UI_MODE_SERVICE);
        boolean tvMode = ui != null && ui.getCurrentModeType() == Configuration.UI_MODE_TYPE_TELEVISION;
        return tvMode
            || getPackageManager().hasSystemFeature("amazon.hardware.fire_tv")
            || getPackageManager().hasSystemFeature("android.software.leanback");
    }

    private void openOutside(String url) {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
        } catch (Exception ignored) {
            // no browser on this device (some TVs): stay put
        }
    }

    /** Lets the game page use Android's share sheet for the Invite button. */
    private class Bridge {
        @JavascriptInterface
        public void share(String text, String url) {
            Intent send = new Intent(Intent.ACTION_SEND);
            send.setType("text/plain");
            send.putExtra(Intent.EXTRA_SUBJECT, "Fictionary Party");
            send.putExtra(Intent.EXTRA_TEXT, text + "\n" + url);
            Intent chooser = Intent.createChooser(send, "Invite to Fictionary");
            chooser.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(chooser);
        }
    }

    private void showOffline() {
        if (showingOffline) return;
        showingOffline = true;
        String html = "<!doctype html><html><head><meta name='viewport' content='width=device-width,initial-scale=1'>"
            + "<style>body{margin:0;min-height:100vh;display:flex;flex-direction:column;align-items:center;"
            + "justify-content:center;gap:24px;background:#1c2a6b;color:#fff;font-family:Georgia,serif;"
            + "text-align:center;padding:0 8vw;box-sizing:border-box}h1{font-size:" + (isTv ? "6vw" : "40px") + ";margin:0}"
            + "h1 span{color:#ffc23d}p{font-family:sans-serif;color:#a9b3e6;font-size:" + (isTv ? "2.4vw" : "17px") + ";margin:0}"
            + "button{font:700 " + (isTv ? "2.6vw" : "18px") + " sans-serif;background:#ffc23d;color:#2a1f00;border:0;"
            + "border-radius:12px;padding:.8em 1.6em}button:focus{outline:4px solid #fff;outline-offset:4px}</style></head><body>"
            + "<h1>Fiction<span>ary</span></h1>"
            + "<p>Can't reach the game right now. Check that this " + (isTv ? "TV" : "phone") + " is online, then try again.</p>"
            + "<button id='b' autofocus onclick=\"location.href='" + homeUrl + "'\">Try again</button>"
            + "<script>document.getElementById('b').focus()</script></body></html>";
        web.loadDataWithBaseURL("about:blank", html, "text/html", "utf-8", null);
    }

    @Override
    public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (keyCode == KeyEvent.KEYCODE_BACK) {
            if (showingOffline) {
                finish();
                return true;
            }
            if (web.canGoBack()) {
                web.goBack();
                return true;
            }
        }
        if (isTv && keyCode == KeyEvent.KEYCODE_MENU) {    // the ☰ remote button reloads the game
            showingOffline = false;
            web.loadUrl(homeUrl);
            return true;
        }
        return super.onKeyDown(keyCode, event);
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (isTv && hasFocus && Build.VERSION.SDK_INT >= 19) {
            getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN
                | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
        }
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        super.onSaveInstanceState(outState);
        web.saveState(outState);
    }

    @Override
    protected void onResume() {
        super.onResume();
        web.onResume();
    }

    @Override
    protected void onPause() {
        web.onPause();
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        if (web != null) web.destroy();
        super.onDestroy();
    }
}
