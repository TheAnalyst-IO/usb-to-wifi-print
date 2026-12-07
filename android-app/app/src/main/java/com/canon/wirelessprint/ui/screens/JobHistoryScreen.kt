package com.canon.wirelessprint.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import com.canon.wirelessprint.data.api.PrintJobDto
import com.canon.wirelessprint.ui.components.AppTopBar
import com.canon.wirelessprint.ui.components.StatusBadge
import com.canon.wirelessprint.ui.theme.*
import java.text.SimpleDateFormat
import java.util.*

@Composable
fun JobHistoryScreen(
    jobs: List<PrintJobDto>,
    onRefresh: () -> Unit,
    modifier: Modifier = Modifier
) {
    var selectedJobForDetails by remember { mutableStateOf<PrintJobDto?>(null) }

    Scaffold(
        topBar = {
            AppTopBar(
                title = "Print History",
                subtitle = "${jobs.size} total jobs recorded",
                onRefresh = onRefresh
            )
        },
        containerColor = BackgroundLight,
        modifier = modifier
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
        ) {
            // Stats summary row
            val completedCount = jobs.count { it.status.lowercase() in listOf("completed", "spooled") }
            val failedCount = jobs.count { it.status.lowercase() == "failed" }

            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp, vertical = 12.dp),
                horizontalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                JobStatCard(
                    title = "Total",
                    count = jobs.size.toString(),
                    color = PrimaryBlue,
                    modifier = Modifier.weight(1f)
                )
                JobStatCard(
                    title = "Spooled / Done",
                    count = completedCount.toString(),
                    color = GreenSuccess,
                    modifier = Modifier.weight(1f)
                )
                JobStatCard(
                    title = "Failed",
                    count = failedCount.toString(),
                    color = RedError,
                    modifier = Modifier.weight(1f)
                )
            }

            if (jobs.isEmpty()) {
                Box(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(32.dp),
                    contentAlignment = Alignment.Center
                ) {
                    Column(
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.Center
                    ) {
                        Icon(
                            imageVector = Icons.Default.Inbox,
                            contentDescription = null,
                            tint = TextMuted,
                            modifier = Modifier.size(56.dp)
                        )
                        Spacer(modifier = Modifier.height(16.dp))
                        Text(
                            text = "No Print Jobs Recorded",
                            fontSize = 17.sp,
                            fontWeight = FontWeight.Bold,
                            color = TextPrimary
                        )
                        Spacer(modifier = Modifier.height(6.dp))
                        Text(
                            text = "Printed documents will appear here with spooler status.",
                            fontSize = 13.sp,
                            color = TextSecondary,
                            textAlign = TextAlign.Center
                        )
                        Spacer(modifier = Modifier.height(20.dp))
                        Button(
                            onClick = onRefresh,
                            colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                            shape = RoundedCornerShape(10.dp)
                        ) {
                            Icon(
                                imageVector = Icons.Default.Refresh,
                                contentDescription = null,
                                modifier = Modifier.size(16.dp)
                            )
                            Spacer(modifier = Modifier.width(6.dp))
                            Text("Refresh History")
                        }
                    }
                }
            } else {
                LazyColumn(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(horizontal = 16.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp),
                    contentPadding = PaddingValues(bottom = 24.dp, top = 4.dp)
                ) {
                    items(jobs, key = { it.jobId }) { job ->
                        JobHistoryCard(
                            job = job,
                            onClick = { selectedJobForDetails = job }
                        )
                    }
                }
            }
        }
    }

    // Job Details Dialog
    selectedJobForDetails?.let { job ->
        JobDetailsDialog(
            job = job,
            onDismiss = { selectedJobForDetails = null }
        )
    }
}

@Composable
private fun JobStatCard(
    title: String,
    count: String,
    color: androidx.compose.ui.graphics.Color,
    modifier: Modifier = Modifier
) {
    Card(
        modifier = modifier,
        shape = RoundedCornerShape(12.dp),
        colors = CardDefaults.cardColors(containerColor = White),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(vertical = 10.dp, horizontal = 12.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Text(
                text = count,
                fontSize = 18.sp,
                fontWeight = FontWeight.Bold,
                color = color
            )
            Spacer(modifier = Modifier.height(2.dp))
            Text(
                text = title,
                fontSize = 11.sp,
                color = TextSecondary,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
        }
    }
}

@Composable
private fun JobHistoryCard(
    job: PrintJobDto,
    onClick: () -> Unit
) {
    val dateStr = remember(job.createdAt) {
        val sdf = SimpleDateFormat("MMM d, yyyy • h:mm a", Locale.getDefault())
        sdf.format(Date((job.createdAt * 1000).toLong()))
    }

    Card(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick),
        shape = RoundedCornerShape(14.dp),
        colors = CardDefaults.cardColors(containerColor = White),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
    ) {
        Column(modifier = Modifier.padding(14.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Box(
                    modifier = Modifier
                        .size(38.dp)
                        .background(SkyBlueLight, RoundedCornerShape(8.dp)),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        imageVector = if (job.fileType.lowercase() == "pdf") Icons.Default.PictureAsPdf else Icons.Default.Image,
                        contentDescription = null,
                        tint = PrimaryBlue,
                        modifier = Modifier.size(20.dp)
                    )
                }

                Spacer(modifier = Modifier.width(12.dp))

                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = job.documentName,
                        fontSize = 14.sp,
                        fontWeight = FontWeight.Bold,
                        color = TextPrimary,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                    Spacer(modifier = Modifier.height(2.dp))
                    Text(
                        text = dateStr,
                        fontSize = 11.sp,
                        color = TextMuted
                    )
                }

                Spacer(modifier = Modifier.width(8.dp))

                StatusBadge(
                    text = job.status.uppercase(),
                    status = job.status
                )
            }

            Spacer(modifier = Modifier.height(10.dp))
            Divider(color = CardBorder, thickness = 0.5.dp)
            Spacer(modifier = Modifier.height(10.dp))

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = "To: ${job.printerName}",
                    fontSize = 12.sp,
                    color = TextSecondary,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f)
                )

                Text(
                    text = "${job.copies} copy • ${job.paperSize} • ${job.orientation.replaceFirstChar { it.uppercase() }}",
                    fontSize = 12.sp,
                    color = TextPrimary,
                    fontWeight = FontWeight.Medium
                )
            }

            if (job.errorMessage != null) {
                Spacer(modifier = Modifier.height(8.dp))
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .background(RedErrorLight, RoundedCornerShape(6.dp))
                        .padding(8.dp)
                ) {
                    Text(
                        text = "Error: ${job.errorMessage}",
                        fontSize = 11.sp,
                        color = RedError
                    )
                }
            }
        }
    }
}

@Composable
private fun JobDetailsDialog(
    job: PrintJobDto,
    onDismiss: () -> Unit
) {
    val createdStr = remember(job.createdAt) {
        val sdf = SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.getDefault())
        sdf.format(Date((job.createdAt * 1000).toLong()))
    }
    val completedStr = remember(job.completedAt) {
        if (job.completedAt != null) {
            val sdf = SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.getDefault())
            sdf.format(Date((job.completedAt * 1000).toLong()))
        } else "Pending"
    }

    Dialog(onDismissRequest = onDismiss) {
        Card(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = White),
            elevation = CardDefaults.cardElevation(defaultElevation = 4.dp)
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(20.dp)
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = "Job Details",
                        fontSize = 17.sp,
                        fontWeight = FontWeight.Bold,
                        color = TextPrimary
                    )
                    StatusBadge(text = job.status.uppercase(), status = job.status)
                }

                Spacer(modifier = Modifier.height(16.dp))

                DetailItem(label = "Job ID", value = job.jobId)
                DetailItem(label = "Document", value = job.documentName)
                DetailItem(label = "Printer", value = job.printerName)
                DetailItem(label = "Copies", value = job.copies.toString())
                DetailItem(label = "Paper Size", value = job.paperSize)
                DetailItem(label = "Orientation", value = job.orientation.replaceFirstChar { it.uppercase() })
                DetailItem(label = "Color Mode", value = job.colorMode.replaceFirstChar { it.uppercase() })
                if (job.spoolerJobId != null) {
                    DetailItem(label = "Windows Spooler ID", value = job.spoolerJobId.toString())
                }
                DetailItem(label = "Submitted At", value = createdStr)
                DetailItem(label = "Completed At", value = completedStr)
                if (job.errorMessage != null) {
                    DetailItem(label = "Error", value = job.errorMessage, isError = true)
                }

                Spacer(modifier = Modifier.height(18.dp))

                Button(
                    onClick = onDismiss,
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(8.dp),
                    colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue)
                ) {
                    Text("Close")
                }
            }
        }
    }
}

@Composable
private fun DetailItem(
    label: String,
    value: String,
    isError: Boolean = false
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 4.dp),
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        Text(
            text = label,
            fontSize = 12.sp,
            color = TextSecondary
        )
        Text(
            text = value,
            fontSize = 12.sp,
            fontWeight = FontWeight.Medium,
            color = if (isError) RedError else TextPrimary,
            maxLines = 2,
            overflow = TextOverflow.Ellipsis
        )
    }
}
