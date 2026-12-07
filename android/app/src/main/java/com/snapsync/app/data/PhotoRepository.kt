package com.snapsync.app.data

import android.content.ContentResolver
import android.content.Context
import android.net.Uri
import android.os.Build
import android.provider.OpenableColumns
import java.io.IOException
import java.io.OutputStream
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody
import okio.BufferedSink
import retrofit2.HttpException

/** Result of the Test Connection probe. */
sealed interface ConnectionResult {
    data object Connected : ConnectionResult
    data class Failed(val message: String) : ConnectionResult
}

/**
 * Talks to the laptop server. All Android framework access (ContentResolver)
 * stays here — never treat content:// URIs as file paths.
 */
class PhotoRepository(private val context: Context) {

    suspend fun testConnection(baseUrl: String): ConnectionResult {
        return try {
            val health = ApiClient.service(baseUrl).health()
            if (health.status == "ok" && health.service == "SnapSync") {
                ConnectionResult.Connected
            } else {
                ConnectionResult.Failed("Unexpected server reply. Is this SnapSync?")
            }
        } catch (e: Exception) {
            ConnectionResult.Failed(userMessage(e))
        }
    }

    /**
     * Streams the picked photo to POST /api/v1/photos without loading it
     * fully into memory. [onProgress] gets (bytesSent, totalBytesOrMinusOne).
     */
    suspend fun uploadPhoto(
        baseUrl: String,
        uri: Uri,
        deviceId: String?,
        onProgress: (sent: Long, total: Long) -> Unit,
    ): Result<UploadResponse> {
        return try {
            val part = multipartPart(uri, onProgress)
            val devicePart = deviceId?.let { RequestBody.create("text/plain".toMediaTypeOrNull(), it) }
            Result.success(ApiClient.service(baseUrl).uploadPhoto(part, devicePart))
        } catch (e: Exception) {
            Result.failure(Exception(userMessage(e)))
        }
    }

    /**
     * Streams ANY file (photo, video, exe, zip…) to POST /api/v1/files —
     * the generic endpoint with no type whitelist and a 1 GiB cap.
     */
    suspend fun uploadFile(
        baseUrl: String,
        uri: Uri,
        deviceId: String?,
        onProgress: (sent: Long, total: Long) -> Unit,
    ): Result<FileUploadResponse> {
        return try {
            val part = multipartPart(uri, onProgress)
            val devicePart = deviceId?.let { RequestBody.create("text/plain".toMediaTypeOrNull(), it) }
            Result.success(ApiClient.service(baseUrl).uploadFile(part, devicePart))
        } catch (e: Exception) {
            Result.failure(Exception(userMessage(e)))
        }
    }

    /** Build the streaming multipart part for any content:// URI. */
    private fun multipartPart(
        uri: Uri,
        onProgress: (sent: Long, total: Long) -> Unit,
    ): MultipartBody.Part {
        val resolver = context.contentResolver
        val mime = resolver.getType(uri) ?: "application/octet-stream"
        val total = querySize(resolver, uri)
        val fileName = queryDisplayName(resolver, uri)

        val body = object : RequestBody() {
            override fun contentType() = mime.toMediaTypeOrNull()
            override fun contentLength(): Long = total
            override fun writeTo(sink: BufferedSink) {
                val input = resolver.openInputStream(uri)
                    ?: throw IOException("Cannot open the selected file.")
                input.use { stream ->
                    stream.copyTo(CountingOutputStream(sink.outputStream(), onProgress, total))
                }
            }
        }
        return MultipartBody.Part.createFormData("file", fileName, body)
    }

    private fun querySize(resolver: ContentResolver, uri: Uri): Long {
        resolver.query(uri, null, null, null, null)?.use { cursor ->
            val idx = cursor.getColumnIndex(OpenableColumns.SIZE)
            if (idx != -1 && cursor.moveToFirst()) {
                val size = cursor.getLong(idx)
                if (size > 0) return size
            }
        }
        return -1L
    }

    private fun queryDisplayName(resolver: ContentResolver, uri: Uri): String {
        resolver.query(uri, null, null, null, null)?.use { cursor ->
            val idx = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
            if (idx != -1 && cursor.moveToFirst()) {
                cursor.getString(idx)?.takeIf { it.isNotBlank() }?.let { return it }
            }
        }
        return "file.bin"
    }

    /** Never show a bare "something went wrong" when a cause is known. */
    fun userMessage(e: Throwable): String = when (e) {
        is UnknownHostException ->
            "Server unreachable: unknown host. Check the IP address."
        is ConnectException ->
            "Server unreachable: connection refused. Is the server running and the port open?"
        is SocketTimeoutException ->
            "Timed out waiting for the server. Same Wi-Fi? Server awake?"
        is IllegalArgumentException ->
            e.message ?: "Invalid server address."
        is HttpException ->
            when (e.code()) {
                413 -> "File too large for the server limit."
                415 -> "Server rejected the file type."
                else -> "Server error (${e.code()}). See server logs."
            }
        is IOException ->
            "Network error: ${e.message ?: "connection lost"}. Queued work will retry later."
        else ->
            e.message ?: "Unexpected error."
    }

    /** Device label sent with uploads (best-effort, non-identifying). */
    fun defaultDeviceId(): String = "${Build.MANUFACTURER} ${Build.MODEL}".trim()

    private class CountingOutputStream(
        out: OutputStream,
        private val onProgress: (sent: Long, total: Long) -> Unit,
        private val total: Long,
    ) : OutputStream() {
        private val delegate = out
        private var sent = 0L
        override fun write(b: Int) {
            delegate.write(b)
            sent += 1
            onProgress(sent, total)
        }
        override fun write(b: ByteArray, off: Int, len: Int) {
            delegate.write(b, off, len)
            sent += len
            onProgress(sent, total)
        }
        override fun flush() = delegate.flush()
        override fun close() = delegate.close()
    }
}
