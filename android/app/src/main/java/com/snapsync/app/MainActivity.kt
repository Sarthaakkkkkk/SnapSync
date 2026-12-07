package com.snapsync.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import com.snapsync.app.ui.SnapSyncApp
import com.snapsync.app.ui.theme.SnapSyncTheme
import com.snapsync.app.ui.SnapSyncViewModel

class MainActivity : ComponentActivity() {

    private val viewModel: SnapSyncViewModel by viewModels()


    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            SnapSyncTheme {
                SnapSyncApp(viewModel = viewModel)
            }
        }
    }
}
