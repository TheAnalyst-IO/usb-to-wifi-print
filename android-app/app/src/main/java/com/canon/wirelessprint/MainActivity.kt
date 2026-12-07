package com.canon.wirelessprint

import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.History
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Print
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import com.canon.wirelessprint.ui.screens.HomeScreen
import com.canon.wirelessprint.ui.screens.JobHistoryScreen
import com.canon.wirelessprint.ui.screens.PrintConfigScreen
import com.canon.wirelessprint.ui.screens.SettingsScreen
import com.canon.wirelessprint.ui.theme.BackgroundLight
import com.canon.wirelessprint.ui.theme.CanonWirelessPrintTheme
import com.canon.wirelessprint.ui.theme.PrimaryBlue
import com.canon.wirelessprint.ui.theme.TextMuted
import com.canon.wirelessprint.ui.theme.White
import com.canon.wirelessprint.ui.viewmodel.PrintViewModel
import com.canon.wirelessprint.ui.viewmodel.SettingsViewModel
import com.canon.wirelessprint.util.FileUtils

class MainActivity : ComponentActivity() {

    private val printViewModel: PrintViewModel by viewModels {
        PrintViewModel.Factory((application as CanonPrintApp).printRepository)
    }

    private val settingsViewModel: SettingsViewModel by viewModels {
        SettingsViewModel.Factory(
            (application as CanonPrintApp).settingsRepository,
            (application as CanonPrintApp).printRepository
        )
    }

    private val targetTabState = mutableIntStateOf(0)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        handleIncomingIntent(intent)

        setContent {
            CanonWirelessPrintTheme {
                MainAppScreen(
                    printViewModel = printViewModel,
                    settingsViewModel = settingsViewModel,
                    targetTab = targetTabState.intValue
                )
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        handleIncomingIntent(intent)
    }

    private fun handleIncomingIntent(intent: Intent?) {
        if (intent == null) return
        val action = intent.action

        if (action == Intent.ACTION_SEND) {
            val uri: Uri? = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                intent.getParcelableExtra(Intent.EXTRA_STREAM, Uri::class.java)
            } else {
                @Suppress("DEPRECATION")
                intent.getParcelableExtra(Intent.EXTRA_STREAM)
            } ?: intent.clipData?.getItemAt(0)?.uri ?: intent.data

            if (uri != null) {
                lifecycleScope.launch(Dispatchers.IO) {
                    val doc = FileUtils.getDocumentItem(this@MainActivity, uri)
                    withContext(Dispatchers.Main) {
                        printViewModel.selectDocument(doc)
                        targetTabState.intValue = 1 // Switch directly to Print Configuration tab
                    }
                }
            }
        } else if (action == Intent.ACTION_SEND_MULTIPLE) {
            val uris: ArrayList<Uri>? = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                intent.getParcelableArrayListExtra(Intent.EXTRA_STREAM, Uri::class.java)
            } else {
                @Suppress("DEPRECATION")
                intent.getParcelableArrayListExtra(Intent.EXTRA_STREAM)
            }

            val firstUri = uris?.firstOrNull() ?: intent.clipData?.getItemAt(0)?.uri
            if (firstUri != null) {
                lifecycleScope.launch(Dispatchers.IO) {
                    val doc = FileUtils.getDocumentItem(this@MainActivity, firstUri)
                    withContext(Dispatchers.Main) {
                        printViewModel.selectDocument(doc)
                        targetTabState.intValue = 1
                    }
                }
            }
        }
    }
}

@Composable
fun MainAppScreen(
    printViewModel: PrintViewModel,
    settingsViewModel: SettingsViewModel,
    targetTab: Int = 0
) {
    val context = LocalContext.current
    var selectedTab by remember { mutableIntStateOf(targetTab) }

    // When a shared document arrives, automatically switch to Print tab
    LaunchedEffect(targetTab) {
        if (targetTab != 0) {
            selectedTab = targetTab
        }
    }

    val printUiState by printViewModel.uiState.collectAsStateWithLifecycle()
    val settingsUiState by settingsViewModel.uiState.collectAsStateWithLifecycle()

    // System File Picker for PDF and Image documents
    val filePickerLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument()
    ) { uri: Uri? ->
        if (uri != null) {
            val documentItem = FileUtils.getDocumentItem(context, uri)
            printViewModel.selectDocument(documentItem)
            selectedTab = 1 // Switch directly to Print Config tab
        }
    }

    val openPicker = {
        filePickerLauncher.launch(
            arrayOf(
                "application/pdf",
                "image/jpeg",
                "image/png",
                "image/jpg",
                "image/webp"
            )
        )
    }

    Scaffold(
        containerColor = BackgroundLight,
        bottomBar = {
            NavigationBar(
                containerColor = White,
                tonalElevation = 4.dp
            ) {
                NavigationBarItem(
                    selected = selectedTab == 0,
                    onClick = { selectedTab = 0 },
                    icon = { Icon(Icons.Default.Home, contentDescription = "Home") },
                    label = { Text("Home") },
                    colors = NavigationBarItemDefaults.colors(
                        selectedIconColor = PrimaryBlue,
                        selectedTextColor = PrimaryBlue,
                        unselectedIconColor = TextMuted,
                        unselectedTextColor = TextMuted,
                        indicatorColor = com.canon.wirelessprint.ui.theme.SkyBlue
                    )
                )
                NavigationBarItem(
                    selected = selectedTab == 1,
                    onClick = { selectedTab = 1 },
                    icon = { Icon(Icons.Default.Print, contentDescription = "Print") },
                    label = { Text("Print") },
                    colors = NavigationBarItemDefaults.colors(
                        selectedIconColor = PrimaryBlue,
                        selectedTextColor = PrimaryBlue,
                        unselectedIconColor = TextMuted,
                        unselectedTextColor = TextMuted,
                        indicatorColor = com.canon.wirelessprint.ui.theme.SkyBlue
                    )
                )
                NavigationBarItem(
                    selected = selectedTab == 2,
                    onClick = {
                        selectedTab = 2
                        printViewModel.loadRecentJobs()
                    },
                    icon = { Icon(Icons.Default.History, contentDescription = "History") },
                    label = { Text("History") },
                    colors = NavigationBarItemDefaults.colors(
                        selectedIconColor = PrimaryBlue,
                        selectedTextColor = PrimaryBlue,
                        unselectedIconColor = TextMuted,
                        unselectedTextColor = TextMuted,
                        indicatorColor = com.canon.wirelessprint.ui.theme.SkyBlue
                    )
                )
                NavigationBarItem(
                    selected = selectedTab == 3,
                    onClick = { selectedTab = 3 },
                    icon = { Icon(Icons.Default.Settings, contentDescription = "Settings") },
                    label = { Text("Settings") },
                    colors = NavigationBarItemDefaults.colors(
                        selectedIconColor = PrimaryBlue,
                        selectedTextColor = PrimaryBlue,
                        unselectedIconColor = TextMuted,
                        unselectedTextColor = TextMuted,
                        indicatorColor = com.canon.wirelessprint.ui.theme.SkyBlue
                    )
                )
            }
        }
    ) { innerPadding ->
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
        ) {
            when (selectedTab) {
                0 -> HomeScreen(
                    uiState = printUiState,
                    onRefresh = { printViewModel.refreshAll() },
                    onPickDocument = openPicker,
                    onNavigateToPrint = { selectedTab = 1 },
                    onNavigateToHistory = {
                        printViewModel.loadRecentJobs()
                        selectedTab = 2
                    },
                    onNavigateToSettings = { selectedTab = 3 }
                )
                1 -> PrintConfigScreen(
                    uiState = printUiState,
                    onPickDocument = openPicker,
                    onSelectPrinter = { printViewModel.selectPrinter(it) },
                    onUpdateCopies = { printViewModel.updateCopies(it) },
                    onUpdateOrientation = { printViewModel.updateOrientation(it) },
                    onUpdatePaperSize = { printViewModel.updatePaperSize(it) },
                    onUpdateColorMode = { printViewModel.updateColorMode(it) },
                    onUpdatePageRange = { printViewModel.updatePageRange(it) },
                    onSubmitPrint = { printViewModel.submitPrint(context) },
                    onDismissDialog = { printViewModel.dismissPrintDialog() },
                    onViewHistory = {
                        printViewModel.loadRecentJobs()
                        selectedTab = 2
                    }
                )
                2 -> JobHistoryScreen(
                    jobs = printUiState.recentJobs,
                    onRefresh = { printViewModel.loadRecentJobs() }
                )
                3 -> SettingsScreen(
                    uiState = settingsUiState,
                    onIpChanged = { settingsViewModel.onIpChanged(it) },
                    onPortChanged = { settingsViewModel.onPortChanged(it) },
                    onTestConnection = { settingsViewModel.testConnection() },
                    onSaveSettings = {
                        settingsViewModel.saveSettings()
                        printViewModel.refreshAll()
                    },
                    onResetDefaults = {
                        settingsViewModel.resetDefaults()
                        printViewModel.refreshAll()
                    }
                )
            }
        }
    }
}
