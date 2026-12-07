package com.snapsync.app.ui

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import coil.compose.AsyncImage
import com.snapsync.app.data.FileUploadResponse

/**
 * Home: server address + Test Connection + two pickers (photo/video via the
 * system Photo Picker, any file via SAF OpenDocument) + manual upload.
 * All uploads go to POST /api/v1/files (no type whitelist, 1 GiB cap).
 */
@Composable
fun HomeScreen(viewModel: SnapSyncViewModel) {
    val serverUrl by viewModel.serverUrl.collectAsState()
    val connection by viewModel.connection.collectAsState()
    val selectedPhoto by viewModel.selectedPhoto.collectAsState()
    val upload by viewModel.upload.collectAsState()

    var urlDraft by rememberSaveable(serverUrl) { mutableStateOf(serverUrl) }

    val picker = rememberLauncherForActivityResult(
        ActivityResultContracts.PickVisualMedia()
    ) { uri -> viewModel.selectPhoto(uri) }
    // Any file type: SAF document picker (exe, zip, pdf, video…).
    val filePicker = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri -> viewModel.selectPhoto(uri) }
    val context = LocalContext.current
    val pickerAvailable = remember { ActivityResultContracts.PickVisualMedia.isPhotoPickerAvailable(context) }

    Column(
        modifier = Modifier.fillMaxSize().padding(16.dp).verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text("SnapSync", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)

        ConnectionCard(
            state = connection,
            urlDraft = urlDraft,
            onDraftChange = { urlDraft = it },
            onSave = { viewModel.saveServerUrl(urlDraft) },
            onTest = { viewModel.saveServerUrl(urlDraft); viewModel.testConnection() },
        )

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = {
                if (pickerAvailable) {
                    picker.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageAndVideo))
                } else {
                    filePicker.launch(arrayOf("image/*", "video/*"))
                }
            }) { Text("Photo/Video") }
            Button(onClick = { filePicker.launch(arrayOf("*/*")) }) { Text("Browse files") }
            if (selectedPhoto != null) {
                OutlinedButton(onClick = { viewModel.clearSelection() }) { Text("Clear") }
            }
        }

        selectedPhoto?.let { uri ->
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    val mime = remember(uri) { context.contentResolver.getType(uri) }
                    if (mime != null && (mime.startsWith("image/") || mime.startsWith("video/"))) {
                        AsyncImage(
                            model = uri,
                            contentDescription = "Selected file preview",
                            modifier = Modifier.fillMaxWidth().height(240.dp),
                            contentScale = ContentScale.Crop,
                        )
                    } else {
                        Text(
                            "File selected (${mime ?: "unknown type"}) — preview not available.",
                            style = MaterialTheme.typography.bodyMedium,
                        )
                    }
                    val uploading = upload is UploadState.Uploading
                    Button(
                        onClick = { viewModel.uploadSelected() },
                        enabled = !uploading,
                        modifier = Modifier.fillMaxWidth(),
                    ) { Text(if (uploading) "Uploading…" else "Upload to PC") }
                }
            }
        }

        UploadStatusCard(state = upload)
    }
}

/** Human-readable size: B / KB / MB / GB. */
private fun formatSize(bytes: Long): String = when {
    bytes < 1024 -> "$bytes B"
    bytes < 1024 * 1024 -> "${bytes / 1024} KB"
    bytes < 1024L * 1024 * 1024 -> String.format("%.1f MB", bytes / (1024.0 * 1024.0))
    else -> String.format("%.2f GB", bytes / (1024.0 * 1024.0 * 1024.0))
}

@Composable
private fun ConnectionCard(
    state: ConnectionState,
    urlDraft: String,
    onDraftChange: (String) -> Unit,
    onSave: () -> Unit,
    onTest: () -> Unit,
) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            val (dot, label) = when (state) {
                ConnectionState.Idle -> "○" to "Not tested yet"
                ConnectionState.Checking -> "◌" to "Testing…"
                ConnectionState.Connected -> "●" to "Connected"
                is ConnectionState.Failed -> "●" to "Not connected"
            }
            val color = when (state) {
                ConnectionState.Connected -> MaterialTheme.colorScheme.primary
                is ConnectionState.Failed -> MaterialTheme.colorScheme.error
                else -> MaterialTheme.colorScheme.onSurfaceVariant
            }
            Text("$dot  $label", color = color, fontWeight = FontWeight.SemiBold)

            OutlinedTextField(
                value = urlDraft,
                onValueChange = onDraftChange,
                label = { Text("Server address") },
                placeholder = { Text("http://192.168.1.10:8000") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(onClick = onTest) { Text("Test Connection") }
                OutlinedButton(onClick = onSave) { Text("Save") }
            }
            if (state is ConnectionState.Checking) {
                CircularProgressIndicator()
            }
            if (state is ConnectionState.Failed) {
                Text(state.message, color = MaterialTheme.colorScheme.error)
            }
        }
    }
}

@Composable
private fun UploadStatusCard(state: UploadState) {
    when (state) {
        UploadState.Idle -> Unit
        is UploadState.Uploading -> {
            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.secondaryContainer),
            ) {
                Column(
                    modifier = Modifier.padding(12.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    Text("Uploading…", fontWeight = FontWeight.SemiBold)
                    if (state.total > 0) {
                        LinearProgressIndicator(
                            progress = { (state.sent.toFloat() / state.total).coerceIn(0f, 1f) },
                            modifier = Modifier.fillMaxWidth(),
                        )
                        Text("${formatSize(state.sent)} / ${formatSize(state.total)}")
                    } else {
                        CircularProgressIndicator()
                    }
                }
            }
        }
        is UploadState.Uploaded -> {
            val r: FileUploadResponse = state.response
            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.primaryContainer),
            ) {
                Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text("Uploaded ✓", fontWeight = FontWeight.Bold)
                    Text("File: ${r.filename}")
                    Text("Size: ${formatSize(r.size)}")
                    Text("Type: ${r.contentType}")
                    Text("Checksum: ${r.checksum.take(16)}…")
                    if (r.duplicate) Text("Note: server already had this file (no duplicate stored).")
                }
            }
            Spacer(modifier = Modifier.height(0.dp))
        }
        is UploadState.Failed -> {
            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer),
            ) {
                Text(
                    "Upload failed: ${state.message}",
                    modifier = Modifier.padding(12.dp),
                    color = MaterialTheme.colorScheme.onErrorContainer,
                )
            }
        }
    }
}
