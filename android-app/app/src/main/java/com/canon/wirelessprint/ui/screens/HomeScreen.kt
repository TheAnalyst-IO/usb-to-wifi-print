package com.canon.wirelessprint.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.canon.wirelessprint.data.api.PrintJobDto
import com.canon.wirelessprint.ui.components.AppTopBar
import com.canon.wirelessprint.ui.components.DocumentPreview
import com.canon.wirelessprint.ui.components.StatusBadge
import com.canon.wirelessprint.ui.theme.*
import com.canon.wirelessprint.ui.viewmodel.PrintUiState
import java.text.SimpleDateFormat
import java.util.*

@Composable
fun HomeScreen(
    uiState: PrintUiState,
    onRefresh: () -> Unit,
    onPickDocument: () -> Unit,
    onNavigateToPrint: () -> Unit,
    onNavigateToHistory: () -> Unit,
    onNavigateToSettings: () -> Unit,
    modifier: Modifier = Modifier
) {
    Scaffold(
        topBar = {
            AppTopBar(
                title = "Canon Wireless Print",
                subtitle = "Windows Print Bridge",
                onRefresh = onRefresh
            )
        },
        containerColor = BackgroundLight,
        modifier = modifier
    ) { innerPadding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
            contentPadding = PaddingValues(vertical = 16.dp)
        ) {
            // 1. Server Connection Status Card
            item {
                ServerStatusCard(
                    isConnected = uiState.isConnected,
                    isConnecting = uiState.isConnecting,
                    hostIp = uiState.healthInfo?.hostIp ?: "192.168.1.37",
                    port = uiState.healthInfo?.port ?: 8765,
                    globalError = uiState.globalError,
                    onNavigateToSettings = onNavigateToSettings,
                    onRefresh = onRefresh
                )
            }

            // 2. Detected Printer Card
            item {
                PrinterCard(
                    uiState = uiState,
                    onNavigateToSettings = onNavigateToSettings
                )
            }

            // 3. Document Selection Action Card
            item {
                DocumentActionCard(
                    uiState = uiState,
                    onPickDocument = onPickDocument,
                    onNavigateToPrint = onNavigateToPrint
                )
            }

            // 4. Quick Recent Jobs Header
            item {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = "Recent Print Jobs",
                        fontSize = 17.sp,
                        fontWeight = FontWeight.Bold,
                        color = TextPrimary
                    )
                    if (uiState.recentJobs.isNotEmpty()) {
                        TextButton(onClick = onNavigateToHistory) {
                            Text(text = "View All (${uiState.recentJobs.size})", color = PrimaryBlue)
                        }
                    }
                }
            }

            // Recent jobs items (show up to 3)
            val recentPreview = uiState.recentJobs.take(3)
            if (recentPreview.isEmpty()) {
                item {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        colors = CardDefaults.cardColors(containerColor = White),
                        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
                    ) {
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(24.dp),
                            horizontalAlignment = Alignment.CenterHorizontally
                        ) {
                            Icon(
                                imageVector = Icons.Default.History,
                                contentDescription = null,
                                tint = TextMuted,
                                modifier = Modifier.size(36.dp)
                            )
                            Spacer(modifier = Modifier.height(8.dp))
                            Text(
                                text = "No print jobs submitted yet",
                                fontSize = 14.sp,
                                color = TextSecondary
                            )
                        }
                    }
                }
            } else {
                items(recentPreview) { job ->
                    RecentJobItem(job = job, onClick = onNavigateToHistory)
                }
            }
        }
    }
}

@Composable
private fun ServerStatusCard(
    isConnected: Boolean,
    isConnecting: Boolean,
    hostIp: String,
    port: Int,
    globalError: String?,
    onNavigateToSettings: () -> Unit,
    onRefresh: () -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = White),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
    ) {
        Column(modifier = Modifier.padding(16.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Box(
                    modifier = Modifier
                        .size(10.dp)
                        .background(
                            color = when {
                                isConnecting -> YellowWarning
                                isConnected -> GreenSuccess
                                else -> RedError
                            },
                            shape = CircleShape
                        )
                )
                Spacer(modifier = Modifier.width(8.dp))
                Text(
                    text = when {
                        isConnecting -> "Connecting to Print Bridge..."
                        isConnected -> "Connected to Windows Print Bridge"
                        else -> "Print Bridge Offline / Unreachable"
                    },
                    fontSize = 14.sp,
                    fontWeight = FontWeight.SemiBold,
                    color = TextPrimary,
                    modifier = Modifier.weight(1f)
                )

                IconButton(
                    onClick = onRefresh,
                    modifier = Modifier.size(28.dp)
                ) {
                    Icon(
                        imageVector = Icons.Default.Refresh,
                        contentDescription = "Refresh",
                        tint = PrimaryBlue,
                        modifier = Modifier.size(18.dp)
                    )
                }
            }

            Spacer(modifier = Modifier.height(8.dp))

            Text(
                text = "Target: http://$hostIp:$port",
                fontSize = 13.sp,
                color = TextSecondary
            )

            if (!isConnected && globalError != null) {
                Spacer(modifier = Modifier.height(8.dp))
                Text(
                    text = globalError,
                    fontSize = 12.sp,
                    color = RedError
                )
                Spacer(modifier = Modifier.height(6.dp))
                OutlinedButton(
                    onClick = onNavigateToSettings,
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(8.dp)
                ) {
                    Icon(
                        imageVector = Icons.Default.Settings,
                        contentDescription = null,
                        modifier = Modifier.size(16.dp)
                    )
                    Spacer(modifier = Modifier.width(8.dp))
                    Text(text = "Configure Server IP in Settings", fontSize = 13.sp)
                }
            }
        }
    }
}

@Composable
private fun PrinterCard(
    uiState: PrintUiState,
    onNavigateToSettings: () -> Unit
) {
    val canonPrinter = uiState.printers.firstOrNull { it.isCanon }
    val defaultPrinter = uiState.printers.firstOrNull { it.isDefault }
    val activePrinter = canonPrinter ?: defaultPrinter

    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = if (canonPrinter != null) SkyBlueLight else White
        ),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
    ) {
        Column(modifier = Modifier.padding(16.dp)) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                modifier = Modifier.fillMaxWidth()
            ) {
                Box(
                    modifier = Modifier
                        .size(44.dp)
                        .background(
                            if (canonPrinter != null) PrimaryBlue else SkyBlue,
                            RoundedCornerShape(12.dp)
                        ),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        imageVector = Icons.Default.Print,
                        contentDescription = null,
                        tint = if (canonPrinter != null) White else PrimaryBlue,
                        modifier = Modifier.size(24.dp)
                    )
                }

                Spacer(modifier = Modifier.width(12.dp))

                Column(modifier = Modifier.weight(1f)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(
                            text = activePrinter?.name ?: "Canon G2010 series",
                            fontSize = 16.sp,
                            fontWeight = FontWeight.Bold,
                            color = TextPrimary,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }

                    Spacer(modifier = Modifier.height(4.dp))

                    Text(
                        text = buildString {
                            if (activePrinter != null) {
                                append("Port: ${activePrinter.port}")
                                if (activePrinter.isCanon) append(" • Canon PIXMA")
                            } else if (uiState.isConnected) {
                                append("Detecting Windows printers...")
                            } else {
                                append("Waiting for bridge connection...")
                            }
                        },
                        fontSize = 12.sp,
                        color = TextSecondary
                    )
                }

                Spacer(modifier = Modifier.width(8.dp))

                StatusBadge(
                    text = activePrinter?.statusText?.ifBlank { "Ready" } ?: if (uiState.isConnected) "Offline" else "Waiting",
                    status = if (uiState.isConnected && activePrinter != null) "ready" else "waiting"
                )
            }
        }
    }
}

@Composable
private fun DocumentActionCard(
    uiState: PrintUiState,
    onPickDocument: () -> Unit,
    onNavigateToPrint: () -> Unit
) {
    val selectedDoc = uiState.selectedDocument

    if (selectedDoc == null) {
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = White),
            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(20.dp),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                Box(
                    modifier = Modifier
                        .size(56.dp)
                        .background(SkyBlue, CircleShape),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        imageVector = Icons.Default.UploadFile,
                        contentDescription = null,
                        tint = PrimaryBlue,
                        modifier = Modifier.size(30.dp)
                    )
                }

                Spacer(modifier = Modifier.height(12.dp))

                Text(
                    text = "Select Document to Print",
                    fontSize = 16.sp,
                    fontWeight = FontWeight.Bold,
                    color = TextPrimary
                )

                Spacer(modifier = Modifier.height(4.dp))

                Text(
                    text = "Supports PDF, JPG, JPEG and PNG formats",
                    fontSize = 13.sp,
                    color = TextSecondary
                )

                Spacer(modifier = Modifier.height(16.dp))

                Button(
                    onClick = onPickDocument,
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(12.dp),
                    colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue)
                ) {
                    Icon(
                        imageVector = Icons.Default.AddCircleOutline,
                        contentDescription = null,
                        tint = White,
                        modifier = Modifier.size(18.dp)
                    )
                    Spacer(modifier = Modifier.width(8.dp))
                    Text(
                        text = "Choose Document from Device",
                        color = White,
                        fontWeight = FontWeight.SemiBold
                    )
                }
            }
        }
    } else {
        Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
            DocumentPreview(
                document = selectedDoc,
                onChangeFile = onPickDocument
            )

            Button(
                onClick = onNavigateToPrint,
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(12.dp),
                colors = ButtonDefaults.buttonColors(containerColor = ElectricBlue)
            ) {
                Icon(
                    imageVector = Icons.Default.Print,
                    contentDescription = null,
                    tint = White,
                    modifier = Modifier.size(18.dp)
                )
                Spacer(modifier = Modifier.width(8.dp))
                Text(
                    text = "Configure Print Settings & Print",
                    color = White,
                    fontWeight = FontWeight.Bold
                )
            }
        }
    }
}

@Composable
private fun RecentJobItem(
    job: PrintJobDto,
    onClick: () -> Unit
) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick),
        shape = RoundedCornerShape(12.dp),
        colors = CardDefaults.cardColors(containerColor = White),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(14.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Box(
                modifier = Modifier
                    .size(40.dp)
                    .background(SkyBlueLight, RoundedCornerShape(8.dp)),
                contentAlignment = Alignment.Center
            ) {
                Icon(
                    imageVector = if (job.fileType.lowercase() == "pdf") Icons.Default.PictureAsPdf else Icons.Default.Image,
                    contentDescription = null,
                    tint = PrimaryBlue,
                    modifier = Modifier.size(22.dp)
                )
            }

            Spacer(modifier = Modifier.width(12.dp))

            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = job.documentName,
                    fontSize = 14.sp,
                    fontWeight = FontWeight.SemiBold,
                    color = TextPrimary,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
                Spacer(modifier = Modifier.height(2.dp))
                Text(
                    text = "${job.printerName} • ${job.copies} copy • ${job.paperSize}",
                    fontSize = 12.sp,
                    color = TextSecondary,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
            }

            Spacer(modifier = Modifier.width(8.dp))

            StatusBadge(
                text = job.status.uppercase(),
                status = job.status
            )
        }
    }
}
