package com.snapsync.app.ui

import android.app.Application
import android.net.Uri
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.snapsync.app.data.ConnectionResult
import com.snapsync.app.data.DEFAULT_SERVER_URL
import com.snapsync.app.data.FileUploadResponse
import com.snapsync.app.data.PhotoRepository
import com.snapsync.app.data.ServerSettings
import com.snapsync.app.data.normalizeServerUrl
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

sealed interface ConnectionState {
    data object Idle : ConnectionState
    data object Checking : ConnectionState
    data object Connected : ConnectionState
    data class Failed(val message: String) : ConnectionState
}

sealed interface UploadState {
    data object Idle : UploadState
    data class Uploading(val sent: Long, val total: Long) : UploadState
    data class Uploaded(val response: FileUploadResponse) : UploadState
    data class Failed(val message: String) : UploadState
}

/**
 * Single screen-state holder for Build 3 (manual flow only).
 * Persistence (Room queue) and background work (WorkManager) come later —
 * state here is intentionally in-memory.
 */
class SnapSyncViewModel(application: Application) : AndroidViewModel(application) {

    private val settings = ServerSettings(application)
    private val repository = PhotoRepository(application)

    val serverUrl: StateFlow<String> = settings.serverUrl.stateIn(
        viewModelScope, SharingStarted.Eagerly, DEFAULT_SERVER_URL
    )

    private val _connection = MutableStateFlow<ConnectionState>(ConnectionState.Idle)
    val connection: StateFlow<ConnectionState> = _connection

    private val _selectedPhoto = MutableStateFlow<Uri?>(null)
    val selectedPhoto: StateFlow<Uri?> = _selectedPhoto

    private val _upload = MutableStateFlow<UploadState>(UploadState.Idle)
    val upload: StateFlow<UploadState> = _upload

    fun saveServerUrl(raw: String) {
        viewModelScope.launch {
            try {
                settings.setServerUrl(normalizeServerUrl(raw))
                _connection.value = ConnectionState.Idle
            } catch (e: IllegalArgumentException) {
                _connection.value = ConnectionState.Failed(e.message ?: "Invalid address.")
            }
        }
    }

    fun testConnection() {
        val url = serverUrl.value
        _connection.value = ConnectionState.Checking
        viewModelScope.launch {
            val normalized = try {
                normalizeServerUrl(url)
            } catch (e: IllegalArgumentException) {
                _connection.value = ConnectionState.Failed(e.message ?: "Invalid address.")
                return@launch
            }
            _connection.value = when (val result = repository.testConnection(normalized)) {
                ConnectionResult.Connected -> ConnectionState.Connected
                is ConnectionResult.Failed -> ConnectionState.Failed(result.message)
            }
        }
    }

    fun selectPhoto(uri: Uri?) {
        _selectedPhoto.value = uri
        _upload.value = UploadState.Idle
    }

    fun uploadSelected() {
        val uri = _selectedPhoto.value ?: return
        val url = try {
            normalizeServerUrl(serverUrl.value)
        } catch (e: IllegalArgumentException) {
            _upload.value = UploadState.Failed(e.message ?: "Invalid address.")
            return
        }
        _upload.value = UploadState.Uploading(0, -1)
        viewModelScope.launch {
            val result = repository.uploadFile(url, uri, repository.defaultDeviceId()) { sent, total ->
                _upload.value = UploadState.Uploading(sent, total)
            }
            _upload.value = result.fold(
                onSuccess = { UploadState.Uploaded(it) },
                onFailure = { UploadState.Failed(it.message ?: "Upload failed.") },
            )
        }
    }

    fun clearSelection() {
        _selectedPhoto.value = null
        _upload.value = UploadState.Idle
    }
}
