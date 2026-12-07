package com.snapsync.app.data

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

private val Context.dataStore by preferencesDataStore(name = "snapsync_settings")
private val SERVER_URL_KEY = stringPreferencesKey("server_url")

/** Fallback shown until the user saves their laptop address. */
const val DEFAULT_SERVER_URL = "http://192.168.1.10:8000"

/**
 * Persists the laptop server address. Pure JVM logic (normalisation) lives in
 * [normalizeServerUrl] so it stays unit-testable without Android.
 */
class ServerSettings(private val context: Context) {

    val serverUrl: Flow<String> =
        context.dataStore.data.map { prefs -> prefs[SERVER_URL_KEY] ?: DEFAULT_SERVER_URL }

    suspend fun setServerUrl(url: String) {
        context.dataStore.edit { prefs -> prefs[SERVER_URL_KEY] = url }
    }
}

/**
 * Normalise raw user input into a Retrofit-ready base URL ending in '/'.
 * Accepts "192.168.1.10:8000", "http://.../ " etc. Throws
 * IllegalArgumentException with a user-displayable message on bad input.
 */
fun normalizeServerUrl(raw: String): String {
    val trimmed = raw.trim()
    require(trimmed.isNotEmpty()) { "Server address is empty." }
    val withScheme =
        if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) trimmed
        else "http://$trimmed"
    val uri = try {
        java.net.URI(withScheme)
    } catch (e: Exception) {
        throw IllegalArgumentException("Invalid address: $raw")
    }
    require(!uri.host.isNullOrEmpty()) { "Invalid address: $raw. Example: http://192.168.1.10:8000" }
    val port = if (uri.port == -1) "" else ":${uri.port}"
    return "${uri.scheme}://${uri.host}$port/"
}
