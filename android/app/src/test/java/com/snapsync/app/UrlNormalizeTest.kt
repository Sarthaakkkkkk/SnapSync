package com.snapsync.app

import com.snapsync.app.data.normalizeServerUrl
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

/** Pure-JVM tests for server-address normalisation (no Android needed). */
class UrlNormalizeTest {

    @Test
    fun bareIpPortGetsSchemeAndSlash() {
        assertEquals("http://192.168.1.10:8000/", normalizeServerUrl("192.168.1.10:8000"))
    }

    @Test
    fun whitespaceIsTrimmed() {
        assertEquals("http://192.168.1.10:8000/", normalizeServerUrl("  http://192.168.1.10:8000  "))
    }

    @Test
    fun httpsIsPreserved() {
        assertEquals("https://example.local:8443/", normalizeServerUrl("https://example.local:8443"))
    }

    @Test
    fun emptyThrowsHelpfulMessage() {
        assertThrows(IllegalArgumentException::class.java) { normalizeServerUrl("   ") }
    }

    @Test
    fun garbageThrowsHelpfulMessage() {
        assertThrows(IllegalArgumentException::class.java) { normalizeServerUrl("not a url at all") }
    }
}
