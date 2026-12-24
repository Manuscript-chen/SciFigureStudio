package com.scifigurestudio.app;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Intent;
import android.content.res.AssetManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.MediaStore;
import android.util.Base64;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.InetAddress;
import java.net.URI;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public class MainActivity extends Activity {

    private static final String LOCAL_HOST = "appassets.scifigure.local";
    private static final String START_URL = "https://" + LOCAL_HOST + "/index.html";

    private WebView webView;
    private long lastBackPressMs = 0L;

    @SuppressLint({"SetJavaScriptEnabled", "AddJavascriptInterface"})
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        webView = new WebView(this);
        setContentView(webView);

        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(true);
        settings.setUseWideViewPort(true);
        settings.setLoadWithOverviewMode(true);
        settings.setSupportZoom(false);
        settings.setBuiltInZoomControls(false);
        settings.setDisplayZoomControls(false);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setCacheMode(WebSettings.LOAD_DEFAULT);

        webView.addJavascriptInterface(new AndroidBridge(), "SciFigureAndroid");
        webView.setWebChromeClient(new WebChromeClient());
        webView.setWebViewClient(new LocalAssetWebViewClient(getAssets()));
        webView.loadUrl(START_URL);
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        if (webView != null) {
            webView.evaluateJavascript(
                "(function(){var open=document.querySelector('.modal.open,.popover.open,.ai-drawer.open');if(open){window.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape'}));return 'closed';}return 'none';})()",
                value -> {
                    if (value != null && value.contains("closed")) {
                        return;
                    }
                    long now = System.currentTimeMillis();
                    if (now - lastBackPressMs < 1800L) {
                        finish();
                    } else {
                        lastBackPressMs = now;
                        Toast.makeText(MainActivity.this, "再按一次返回退出科研图匠", Toast.LENGTH_SHORT).show();
                    }
                }
            );
            return;
        }
        super.onBackPressed();
    }

    @Override
    protected void onDestroy() {
        if (webView != null) {
            webView.destroy();
            webView = null;
        }
        super.onDestroy();
    }

    private static final class LocalAssetWebViewClient extends WebViewClient {
        private final AssetManager assets;

        LocalAssetWebViewClient(AssetManager assets) {
            this.assets = assets;
        }

        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
            Uri uri = request.getUrl();
            if (uri == null || !LOCAL_HOST.equalsIgnoreCase(uri.getHost())) {
                return super.shouldInterceptRequest(view, request);
            }
            String rawPath = uri.getPath();
            if (rawPath == null || rawPath.isEmpty() || "/".equals(rawPath)) {
                rawPath = "/index.html";
            }
            String clean = rawPath.replace('\\', '/');
            if (clean.contains("..")) {
                return new WebResourceResponse("text/plain", "utf-8", 403, "Forbidden", null, null);
            }
            String assetPath = "www" + (clean.startsWith("/") ? clean : "/" + clean);
            try {
                InputStream is = assets.open(assetPath);
                String mime = guessMime(assetPath);
                String encoding = isTextMime(mime) ? "utf-8" : null;
                Map<String, String> headers = new HashMap<>();
                headers.put("Cache-Control", "no-store");
                headers.put("Access-Control-Allow-Origin", "https://" + LOCAL_HOST);
                return new WebResourceResponse(mime, encoding, 200, "OK", headers, is);
            } catch (IOException e) {
                return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", null, null);
            }
        }

        private static String guessMime(String path) {
            String low = path.toLowerCase(Locale.ROOT);
            if (low.endsWith(".html")) return "text/html";
            if (low.endsWith(".js") || low.endsWith(".mjs")) return "application/javascript";
            if (low.endsWith(".css")) return "text/css";
            if (low.endsWith(".json")) return "application/json";
            if (low.endsWith(".webmanifest")) return "application/manifest+json";
            if (low.endsWith(".svg")) return "image/svg+xml";
            if (low.endsWith(".png")) return "image/png";
            if (low.endsWith(".jpg") || low.endsWith(".jpeg")) return "image/jpeg";
            if (low.endsWith(".webp")) return "image/webp";
            if (low.endsWith(".ico")) return "image/x-icon";
            return "application/octet-stream";
        }

        private static boolean isTextMime(String mime) {
            return mime.startsWith("text/")
                || "application/javascript".equals(mime)
                || "application/json".equals(mime)
                || "application/manifest+json".equals(mime)
                || "image/svg+xml".equals(mime);
        }
    }

    private final class AndroidBridge {

        @JavascriptInterface
        public String getAppVersion() {
            return "4.0.0";
        }

        @JavascriptInterface
        public String saveFileBase64(String rawName, String mimeType, String base64Data) {
            String safeName = sanitizeFilename(rawName);
            String mime = (mimeType == null || mimeType.trim().isEmpty()) ? "application/octet-stream" : mimeType.trim();
            byte[] bytes;
            try {
                bytes = Base64.decode(base64Data, Base64.DEFAULT);
            } catch (IllegalArgumentException e) {
                return "";
            }
            try {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                    ContentResolver cr = getContentResolver();
                    ContentValues cv = new ContentValues();
                    cv.put(MediaStore.Downloads.DISPLAY_NAME, safeName);
                    cv.put(MediaStore.Downloads.MIME_TYPE, mime);
                    cv.put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/SciFigureStudio");
                    Uri uri = cr.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, cv);
                    if (uri == null) return "";
                    try (OutputStream os = cr.openOutputStream(uri)) {
                        if (os == null) return "";
                        os.write(bytes);
                        os.flush();
                    }
                    runOnUiThread(() -> shareSavedUri(uri, mime, safeName));
                    return "Downloads/SciFigureStudio/" + safeName;
                } else {
                    File base = getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS);
                    File dir = new File(base != null ? base : getFilesDir(), "SciFigureStudio");
                    if (!dir.exists()) dir.mkdirs();
                    File out = new File(dir, safeName);
                    try (FileOutputStream fos = new FileOutputStream(out)) {
                        fos.write(bytes);
                        fos.flush();
                    }
                    return out.getAbsolutePath();
                }
            } catch (IOException e) {
                return "";
            }
        }

        @JavascriptInterface
        public String proxyHttp(String method, String urlStr, String bodyJson, String cookieHeader) {
            JSONObject out = new JSONObject();
            HttpURLConnection conn = null;
            try {
                URI uri = URI.create(urlStr);
                String scheme = uri.getScheme();
                String host = uri.getHost();
                if ((!"http".equalsIgnoreCase(scheme) && !"https".equalsIgnoreCase(scheme)) || !isPrivateLanHost(host)) {
                    out.put("status", 403);
                    out.put("error", "出于安全限制，仅允许连接同一局域网下的私有地址（如 192.168.x.x）。");
                    return out.toString();
                }
                URL url = uri.toURL();
                conn = (HttpURLConnection) url.openConnection();
                conn.setRequestMethod("POST".equalsIgnoreCase(method) ? "POST" : "GET");
                conn.setConnectTimeout(8000);
                conn.setReadTimeout(45000);
                conn.setRequestProperty("Accept", "application/json");
                if (cookieHeader != null && !cookieHeader.trim().isEmpty()) {
                    conn.setRequestProperty("Cookie", cookieHeader.trim());
                }
                if ("POST".equalsIgnoreCase(method)) {
                    conn.setDoOutput(true);
                    conn.setRequestProperty("Content-Type", "application/json; charset=utf-8");
                    byte[] payload = (bodyJson == null ? "{}" : bodyJson).getBytes(StandardCharsets.UTF_8);
                    try (OutputStream os = conn.getOutputStream()) {
                        os.write(payload);
                    }
                }
                int code = conn.getResponseCode();
                InputStream stream = (code >= 200 && code < 400) ? conn.getInputStream() : conn.getErrorStream();
                String respBody = stream != null ? readAllUtf8(stream) : "";
                out.put("status", code);
                out.put("body", respBody);

                Map<String, List<String>> hdrs = conn.getHeaderFields();
                if (hdrs != null) {
                    for (Map.Entry<String, List<String>> entry : hdrs.entrySet()) {
                        if (entry.getKey() != null && "set-cookie".equalsIgnoreCase(entry.getKey()) && entry.getValue() != null && !entry.getValue().isEmpty()) {
                            String rawCookie = entry.getValue().get(0);
                            int semi = rawCookie.indexOf(';');
                            out.put("cookie", semi > 0 ? rawCookie.substring(0, semi) : rawCookie);
                            break;
                        }
                    }
                }
                return out.toString();
            } catch (Exception e) {
                try {
                    out.put("status", 0);
                    out.put("error", e.getMessage() != null ? e.getMessage() : "网络连接失败");
                } catch (Exception ignored) {
                    return "{\"status\":0,\"error\":\"network_error\"}";
                }
                return out.toString();
            } finally {
                if (conn != null) conn.disconnect();
            }
        }
    }

    private void shareSavedUri(Uri uri, String mime, String title) {
        try {
            Intent share = new Intent(Intent.ACTION_SEND);
            share.setType(mime);
            share.putExtra(Intent.EXTRA_STREAM, uri);
            share.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            startActivity(Intent.createChooser(share, "分享或打开 " + title));
        } catch (Exception ignored) {
            Toast.makeText(this, "已保存到下载目录 SciFigureStudio/" + title, Toast.LENGTH_LONG).show();
        }
    }

    private static String sanitizeFilename(String name) {
        if (name == null) return "figure.png";
        String cleaned = name.replaceAll("[^a-zA-Z0-9._\\-\\u4e00-\\u9fa5]", "_").replace("..", "_");
        if (cleaned.isEmpty()) cleaned = "figure.png";
        return cleaned;
    }

    private static boolean isPrivateLanHost(String host) {
        if (host == null || host.trim().isEmpty()) return false;
        String h = host.trim().toLowerCase(Locale.ROOT);
        if ("localhost".equals(h) || "127.0.0.1".equals(h)) return true;
        try {
            InetAddress addr = InetAddress.getByName(h);
            return addr.isSiteLocalAddress() || addr.isLoopbackAddress() || addr.isLinkLocalAddress();
        } catch (Exception e) {
            return false;
        }
    }

    private static String readAllUtf8(InputStream is) throws IOException {
        try (InputStream in = is; ByteArrayOutputStream bos = new ByteArrayOutputStream()) {
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf)) >= 0) {
                bos.write(buf, 0, n);
            }
            return bos.toString("UTF-8");
        }
    }
}
