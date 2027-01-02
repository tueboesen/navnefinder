// Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.tueboesen.navnefinder

import android.app.Activity
import android.app.AlertDialog
import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Intent
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.PersistableBundle
import android.os.SystemClock
import android.provider.Settings
import android.view.HapticFeedbackConstants
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.WindowInsets
import android.view.WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS
import android.view.WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
import android.webkit.JavascriptInterface
import android.webkit.JsPromptResult
import android.webkit.JsResult
import android.webkit.RenderProcessGoneDetail
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.Toast
import android.window.OnBackInvokedDispatcher
import java.io.IOException
import java.util.concurrent.atomic.AtomicReference

/** An address no website can have, reserved by Android for pages that come with an app. The server lets it in by name. */
private const val HOST = "appassets.androidplatform.net"
private const val PICK = 1
private const val SAVE = 2

/**
 * Shows the pages that come with the app (../web, packed by tools/pack.py). Nothing that runs here is ever fetched from
 * the server, only data. The pages do everything themselves, except what a browser would have helped them with: see
 * [Bridge] and web/place.js.
 */
class MainActivity : Activity() {
    private lateinit var frame: FrameLayout
    private var web: WebView? = null
    private var picking: ValueCallback<Array<Uri>>? = null
    private var opened = 0L
    private var saving: String? = null // the text, until a place for it is chosen
    private val link = AtomicReference<String>() // an invitation that opened the app, until the page asks for it

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        saving = state?.getString("saving")
        frame = FrameLayout(this)
        frame.setBackgroundColor(getColor(R.color.background))
        frame.setOnApplyWindowInsetsListener { view, insets -> keepClear(view, insets) }
        setContentView(frame)
        if (Build.VERSION.SDK_INT >= 33) onBackInvokedDispatcher.registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT) { back() }
        if (state == null) follow(intent)
        open()
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        if (follow(intent)) web?.evaluateJavascript("globalThis.navnefinderOpen?.()", null) // a page that isn't ready asks by itself
    }

    /** Keeps the link somebody tapped or scanned. Other apps can send anything here, so only links to our own server. */
    private fun follow(intent: Intent): Boolean {
        val url = intent.data ?: return false
        val again = intent.flags and Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY != 0 // opened from the list of recent apps
        if (again || intent.action != Intent.ACTION_VIEW || url.scheme != "https" || url.host != Uri.parse(BuildConfig.DEFAULT_SERVER).host) return false
        link.set(url.toString())
        return true
    }

    private fun open() {
        val web = try { WebView(this) } catch (_: RuntimeException) { // it is being updated, or switched off
            Toast.makeText(this, R.string.no_webview, Toast.LENGTH_LONG).show()
            return finish()
        }
        this.web = web
        opened = SystemClock.elapsedRealtime()
        web.setBackgroundColor(Color.TRANSPARENT)
        web.settings.apply {
            @Suppress("SetJavaScriptEnabled")
            javaScriptEnabled = true
            domStorageEnabled = true
            allowFileAccess = false
            allowContentAccess = false
        }
        web.webViewClient = Pages()
        web.webChromeClient = Browser()
        web.addJavascriptInterface(Bridge(), "NavnefinderAndroid") // only our own pages are ever shown in here
        frame.addView(web, FrameLayout.LayoutParams(MATCH_PARENT, MATCH_PARENT))
        web.loadUrl("https://$HOST/")
    }

    /** Keeps the page clear of the status bar, the navigation bar, the camera and the keyboard. */
    private fun keepClear(view: View, insets: WindowInsets): WindowInsets {
        if (Build.VERSION.SDK_INT >= 30) {
            val space = insets.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout() or WindowInsets.Type.ime())
            view.setPadding(space.left, space.top, space.right, space.bottom)
            return WindowInsets.CONSUMED
        }
        @Suppress("DEPRECATION")
        view.setPadding(insets.systemWindowInsetLeft, insets.systemWindowInsetTop, insets.systemWindowInsetRight, insets.systemWindowInsetBottom)
        @Suppress("DEPRECATION")
        return insets.consumeSystemWindowInsets()
    }

    /** Colours what is above and below the page like the page, which has designs of its own, and its own light and dark. */
    @Suppress("DEPRECATION") // for Android 14 and older
    private fun paint(top: Int, below: Int) {
        // half of each; where they meet is behind the page
        frame.background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, intArrayOf(top, top, below, below))
        window.statusBarColor = top
        window.navigationBarColor = below
        val lightTop = Color.luminance(top) > 0.4f
        val lightBelow = Color.luminance(below) > 0.4f
        if (Build.VERSION.SDK_INT >= 30) {
            window.insetsController?.setSystemBarsAppearance(
                (if (lightTop) APPEARANCE_LIGHT_STATUS_BARS else 0) or (if (lightBelow) APPEARANCE_LIGHT_NAVIGATION_BARS else 0),
                APPEARANCE_LIGHT_STATUS_BARS or APPEARANCE_LIGHT_NAVIGATION_BARS)
        } else {
            window.decorView.systemUiVisibility = (if (lightTop) View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR else 0) or
                (if (lightBelow) View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR else 0)
        }
    }

    private fun back() {
        val web = web ?: return finish()
        web.evaluateJavascript("globalThis.navnefinderBack?.() ?? false") { if (it != "true") moveTaskToBack(true) }
    }

    @Suppress("OVERRIDE_DEPRECATION", "GestureBackNavigation") // for Android 12 and older
    override fun onBackPressed() = back()

    override fun onResume() { super.onResume(); web?.onResume() }
    override fun onPause() { web?.onPause(); super.onPause() }
    override fun onSaveInstanceState(state: Bundle) {
        super.onSaveInstanceState(state)
        // a group is far smaller than what there is room for, but never crash over it
        saving?.takeIf { it.length < 200_000 }?.let { state.putString("saving", it) }
    }
    override fun onDestroy() {
        web?.let { frame.removeView(it); it.destroy() }
        web = null
        super.onDestroy()
    }

    private fun visit(intent: Intent) {
        try { startActivity(intent) } catch (_: ActivityNotFoundException) { Toast.makeText(this, R.string.no_app, Toast.LENGTH_LONG).show() }
    }

    override fun onActivityResult(request: Int, result: Int, data: Intent?) {
        super.onActivityResult(request, result, data)
        val chosen = data?.data.takeIf { result == RESULT_OK }
        when (request) {
            PICK -> { picking?.onReceiveValue(chosen?.let { arrayOf(it) }); picking = null }
            SAVE -> {
                val text = saving
                saving = null
                if (chosen == null) return
                val done = try {
                    contentResolver.openOutputStream(chosen, "wt")?.use { it.write(text!!.toByteArray()) } != null
                } catch (_: IOException) { false } catch (_: SecurityException) { false } catch (_: NullPointerException) { false }
                Toast.makeText(this, if (done) R.string.saved else R.string.not_saved, Toast.LENGTH_LONG).show()
            }
        }
    }

    private inner class Pages : WebViewClient() {
        /** Everything at our own address comes from the app. What isn't there isn't looked for on the network. */
        override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? {
            if (request.url.host != HOST) return null
            val path = request.url.path.orEmpty().trim('/').ifEmpty { "index.html" }
            val kind = when (path.substringAfterLast('.', "")) {
                "html" -> "text/html"
                "js" -> "text/javascript"
                "css" -> "text/css"
                "svg" -> "image/svg+xml"
                "png" -> "image/png"
                else -> "text/plain"
            }
            return try {
                WebResourceResponse(kind, if (kind == "image/png") null else "utf-8", 200, "OK", mapOf(
                    "Cache-Control" to "no-store",
                    "X-Content-Type-Options" to "nosniff",
                    "Referrer-Policy" to "no-referrer",
                    "Content-Security-Policy" to "default-src 'self'; connect-src 'self' https:; frame-ancestors 'none'; base-uri 'none'",
                ), assets.open("web/$path"))
            } catch (_: IOException) {
                WebResourceResponse("text/plain", "utf-8", 404, "Not Found", emptyMap(), "".byteInputStream())
            }
        }

        /** Links to other places open in the browser. */
        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
            if (request.url.scheme == "https" && request.url.host == HOST) return false
            if (request.url.scheme in listOf("https", "http")) visit(Intent(Intent.ACTION_VIEW, request.url).addCategory(Intent.CATEGORY_BROWSABLE))
            else if (request.url.scheme == "mailto") visit(Intent(Intent.ACTION_SENDTO, request.url))
            return true
        }

        /** Android takes the memory back now and then. All answers are in the phone's database, so start again. */
        override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail): Boolean {
            frame.removeView(view)
            view.destroy()
            if (web !== view) return true
            web = null
            val again = SystemClock.elapsedRealtime() - opened < 60_000 // it isn't about memory then, so don't go round in circles
            if (again) { Toast.makeText(this@MainActivity, R.string.no_webview, Toast.LENGTH_LONG).show(); finish() } else if (!isFinishing) open()
            return true
        }
    }

    private inner class Browser : WebChromeClient() {
        override fun onShowFileChooser(view: WebView, chosen: ValueCallback<Array<Uri>>, params: FileChooserParams): Boolean {
            picking?.onReceiveValue(null)
            picking = chosen
            try {
                // any kind: many phones don't know what a .json file is, and the page checks it
                @Suppress("DEPRECATION")
                startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), PICK)
            } catch (_: ActivityNotFoundException) {
                picking = null
                Toast.makeText(this@MainActivity, R.string.no_app, Toast.LENGTH_LONG).show()
                return false
            }
            return true
        }

        override fun onJsAlert(view: WebView, url: String, message: String, result: JsResult) = ask(message, result, false)
        override fun onJsConfirm(view: WebView, url: String, message: String, result: JsResult) = ask(message, result, true)
        private fun ask(message: String, result: JsResult, choice: Boolean): Boolean {
            AlertDialog.Builder(this@MainActivity).setMessage(message)
                .setPositiveButton(android.R.string.ok) { _, _ -> result.confirm() }
                .apply { if (choice) setNegativeButton(android.R.string.cancel) { _, _ -> result.cancel() } }
                .setOnCancelListener { result.cancel() }.show()
            return true
        }
        override fun onJsPrompt(view: WebView, url: String, message: String, default: String?, result: JsPromptResult): Boolean {
            val field = EditText(this@MainActivity).apply { setText(default) }
            AlertDialog.Builder(this@MainActivity).setMessage(message).setView(field)
                .setPositiveButton(android.R.string.ok) { _, _ -> result.confirm(field.text.toString()) }
                .setOnCancelListener { result.cancel() }.show()
            return true
        }
    }

    /** What the pages can ask the app to do. Called on a thread of its own. */
    private inner class Bridge {
        @JavascriptInterface fun server(): String = BuildConfig.DEFAULT_SERVER

        @JavascriptInterface fun link(): String = link.getAndSet(null).orEmpty()

        /** The name its owner gave the phone, and the model, for the list of one's own devices. Neither needs a permission. */
        @JavascriptInterface fun device(): String {
            val name = Settings.Global.getString(contentResolver, Settings.Global.DEVICE_NAME).orEmpty().trim()
            val model = if (Build.MODEL.startsWith(Build.MANUFACTURER, true)) Build.MODEL else "${Build.MANUFACTURER} ${Build.MODEL}"
            return if (name.isEmpty()) model else if (name.contains(Build.MODEL, true)) name else "$name ($model)"
        }

        @JavascriptInterface fun bars(top: String, below: String) = runOnUiThread { paint(Color.parseColor(top), Color.parseColor(below)) }

        /** Needs no permission, and follows the phone's own setting for it. */
        @JavascriptInterface fun buzz(strong: Boolean) = runOnUiThread {
            frame.performHapticFeedback(if (strong && Build.VERSION.SDK_INT >= 30) HapticFeedbackConstants.CONFIRM else HapticFeedbackConstants.VIRTUAL_KEY)
        }

        @JavascriptInterface fun share(title: String, text: String) = runOnUiThread {
            val message = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_SUBJECT, title).putExtra(Intent.EXTRA_TEXT, text)
            visit(Intent.createChooser(message, null))
        }

        @JavascriptInterface fun copy(text: String) = runOnUiThread {
            val clip = ClipData.newPlainText(getString(R.string.app_name), text)
            // links and codes let somebody in, so Android shouldn't show them on the screen
            clip.description.extras = PersistableBundle().apply { putBoolean("android.content.extra.IS_SENSITIVE", true) }
            getSystemService(ClipboardManager::class.java).setPrimaryClip(clip)
        }

        @JavascriptInterface fun save(name: String, text: String) = runOnUiThread {
            saving = text
            val place = Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/json").putExtra(Intent.EXTRA_TITLE, name)
            try {
                @Suppress("DEPRECATION")
                startActivityForResult(place, SAVE)
            } catch (_: ActivityNotFoundException) {
                saving = null
                Toast.makeText(this@MainActivity, R.string.no_app, Toast.LENGTH_LONG).show()
            }
        }
    }
}
