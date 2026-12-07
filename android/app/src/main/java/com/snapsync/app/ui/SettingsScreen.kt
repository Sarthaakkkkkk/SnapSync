package com.snapsync.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

/**
 * Settings: server address + about. Backup automation (WorkManager, queue)
 * is intentionally NOT here yet — Build 3 is manual upload only.
 */
@Composable
fun SettingsScreen(viewModel: SnapSyncViewModel) {
    val serverUrl by viewModel.serverUrl.collectAsState()
    var urlDraft by rememberSaveable(serverUrl) { mutableStateOf(serverUrl) }

    Column(
        modifier = Modifier.fillMaxSize().padding(16.dp).verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text("Settings", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)

        Card(modifier = Modifier.fillMaxWidth()) {
            Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("Connection", fontWeight = FontWeight.SemiBold)
                OutlinedTextField(
                    value = urlDraft,
                    onValueChange = { urlDraft = it },
                    label = { Text("Server address") },
                    placeholder = { Text("http://192.168.1.10:8000") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                Button(onClick = { viewModel.saveServerUrl(urlDraft) }) { Text("Save") }
                Text(
                    "Use your laptop's Wi-Fi IP (or Tailscale IP when away), port 8000. " +
                        "Example: http://192.168.1.10:8000",
                    style = MaterialTheme.typography.bodySmall,
                )
            }
        }

        Card(modifier = Modifier.fillMaxWidth()) {
            Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text("About", fontWeight = FontWeight.SemiBold)
                Text("SnapSync 0.1.0 — personal photo & file backup. Local network only, no cloud.")
                Text(
                    "Backup-first: deleting an item on the phone never deletes the laptop copy.",
                    style = MaterialTheme.typography.bodySmall,
                )
            }
        }
    }
}
