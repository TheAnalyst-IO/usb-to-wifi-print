package com.canon.wirelessprint.ui.screens

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.canon.wirelessprint.data.api.PrinterDto
import com.canon.wirelessprint.ui.components.AppTopBar
import com.canon.wirelessprint.ui.components.DocumentPreview
import com.canon.wirelessprint.ui.components.StatusBadge
import com.canon.wirelessprint.ui.theme.*
import com.canon.wirelessprint.ui.viewmodel.PrintUiState

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PrintConfigScreen(
    uiState: PrintUiState,
    onPickDocument: () -> Unit,
    onSelectPrinter: (PrinterDto) -> Unit,
    onUpdateCopies: (Int) -> Unit,
    onUpdateOrientation: (String) -> Unit,
    onUpdatePaperSize: (String) -> Unit,
    onUpdateColorMode: (String) -> Unit,
    onUpdatePageRange: (String?) -> Unit,
    onSubmitPrint: () -> Unit,
    onDismissDialog: () -> Unit,
    onViewHistory: () -> Unit,
    modifier: Modifier = Modifier
) {
    val context = LocalContext.current
    var pageRangeText by remember(uiState.printSettings.pageRange) {
        mutableStateOf(uiState.printSettings.pageRange ?: "")
    }

    Scaffold(
        topBar = {
            AppTopBar(
                title = "Print Settings",
                subtitle = uiState.selectedPrinter?.name ?: "Configure Output"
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
            // 1. Document Selection Preview / Prompt
            item {
                if (uiState.selectedDocument != null) {
                    DocumentPreview(
                        document = uiState.selectedDocument,
                        onChangeFile = onPickDocument
                    )
                } else {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(16.dp),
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
                                imageVector = Icons.Default.Description,
                                contentDescription = null,
                                tint = PrimaryBlue,
                                modifier = Modifier.size(48.dp)
                            )
                            Spacer(modifier = Modifier.height(12.dp))
                            Text(
                                text = "No Document Selected",
                                fontSize = 16.sp,
                                fontWeight = FontWeight.Bold,
                                color = TextPrimary
                            )
                            Spacer(modifier = Modifier.height(6.dp))
                            Text(
                                text = "Choose a PDF or image file to configure printing",
                                fontSize = 13.sp,
                                color = TextSecondary,
                                textAlign = TextAlign.Center
                            )
                            Spacer(modifier = Modifier.height(16.dp))
                            Button(
                                onClick = onPickDocument,
                                shape = RoundedCornerShape(10.dp),
                                colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue)
                            ) {
                                Icon(
                                    imageVector = Icons.Default.Add,
                                    contentDescription = null,
                                    modifier = Modifier.size(18.dp)
                                )
                                Spacer(modifier = Modifier.width(8.dp))
                                Text("Select Document")
                            }
                        }
                    }
                }
            }

            // 2. Printer Selection Card
            item {
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(16.dp),
                    colors = CardDefaults.cardColors(containerColor = White),
                    elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
                ) {
                    Column(modifier = Modifier.padding(16.dp)) {
                        Text(
                            text = "Destination Printer",
                            fontSize = 15.sp,
                            fontWeight = FontWeight.Bold,
                            color = TextPrimary
                        )
                        Spacer(modifier = Modifier.height(12.dp))

                        if (uiState.printers.isEmpty()) {
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                modifier = Modifier.padding(vertical = 8.dp)
                            ) {
                                CircularProgressIndicator(
                                    modifier = Modifier.size(18.dp),
                                    strokeWidth = 2.dp,
                                    color = PrimaryBlue
                                )
                                Spacer(modifier = Modifier.width(10.dp))
                                Text(
                                    text = "Searching for printers...",
                                    fontSize = 13.sp,
                                    color = TextSecondary
                                )
                            }
                        } else {
                            uiState.printers.forEach { printer ->
                                val isSelected = uiState.selectedPrinter?.name == printer.name
                                PrinterOptionRow(
                                    printer = printer,
                                    isSelected = isSelected,
                                    onClick = { onSelectPrinter(printer) }
                                )
                                Spacer(modifier = Modifier.height(8.dp))
                            }
                        }
                    }
                }
            }

            // 3. Print Settings Card
            item {
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(16.dp),
                    colors = CardDefaults.cardColors(containerColor = White),
                    elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
                ) {
                    Column(
                        modifier = Modifier.padding(16.dp),
                        verticalArrangement = Arrangement.spacedBy(16.dp)
                    ) {
                        Text(
                            text = "Print Options",
                            fontSize = 15.sp,
                            fontWeight = FontWeight.Bold,
                            color = TextPrimary
                        )

                        // Copies Stepper
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Column {
                                Text(
                                    text = "Number of Copies",
                                    fontSize = 14.sp,
                                    fontWeight = FontWeight.Medium,
                                    color = TextPrimary
                                )
                                Text(
                                    text = "Range: 1 to 99",
                                    fontSize = 12.sp,
                                    color = TextSecondary
                                )
                            }

                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                modifier = Modifier
                                    .background(BackgroundLight, RoundedCornerShape(8.dp))
                                    .border(1.dp, CardBorder, RoundedCornerShape(8.dp))
                                    .padding(horizontal = 4.dp, vertical = 2.dp)
                            ) {
                                IconButton(
                                    onClick = { onUpdateCopies(uiState.printSettings.copies - 1) },
                                    enabled = uiState.printSettings.copies > 1,
                                    modifier = Modifier.size(32.dp)
                                ) {
                                    Icon(
                                        imageVector = Icons.Default.Remove,
                                        contentDescription = "Decrease copies",
                                        tint = if (uiState.printSettings.copies > 1) PrimaryBlue else TextMuted
                                    )
                                }

                                Text(
                                    text = "${uiState.printSettings.copies}",
                                    fontSize = 16.sp,
                                    fontWeight = FontWeight.Bold,
                                    color = TextPrimary,
                                    modifier = Modifier.padding(horizontal = 14.dp)
                                )

                                IconButton(
                                    onClick = { onUpdateCopies(uiState.printSettings.copies + 1) },
                                    enabled = uiState.printSettings.copies < 99,
                                    modifier = Modifier.size(32.dp)
                                ) {
                                    Icon(
                                        imageVector = Icons.Default.Add,
                                        contentDescription = "Increase copies",
                                        tint = if (uiState.printSettings.copies < 99) PrimaryBlue else TextMuted
                                    )
                                }
                            }
                        }

                        Divider(color = CardBorder, thickness = 0.5.dp)

                        // Orientation (Portrait / Landscape)
                        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text(
                                text = "Page Orientation",
                                fontSize = 14.sp,
                                fontWeight = FontWeight.Medium,
                                color = TextPrimary
                            )
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(10.dp)
                            ) {
                                SettingChoiceChip(
                                    text = "Portrait",
                                    icon = Icons.Default.StayCurrentPortrait,
                                    isSelected = uiState.printSettings.orientation == "portrait",
                                    onClick = { onUpdateOrientation("portrait") },
                                    modifier = Modifier.weight(1f)
                                )
                                SettingChoiceChip(
                                    text = "Landscape",
                                    icon = Icons.Default.StayCurrentLandscape,
                                    isSelected = uiState.printSettings.orientation == "landscape",
                                    onClick = { onUpdateOrientation("landscape") },
                                    modifier = Modifier.weight(1f)
                                )
                            }
                        }

                        Divider(color = CardBorder, thickness = 0.5.dp)

                        // Paper Size (A4 / Letter)
                        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Text(
                                    text = "Paper Size",
                                    fontSize = 14.sp,
                                    fontWeight = FontWeight.Medium,
                                    color = TextPrimary
                                )
                                Spacer(modifier = Modifier.width(6.dp))
                                Text(
                                    text = "(Canon G2010 default is A4)",
                                    fontSize = 12.sp,
                                    color = TextSecondary
                                )
                            }
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(10.dp)
                            ) {
                                SettingChoiceChip(
                                    text = "A4 (Standard)",
                                    icon = Icons.Default.Article,
                                    isSelected = uiState.printSettings.paperSize.equals("A4", ignoreCase = true),
                                    onClick = { onUpdatePaperSize("A4") },
                                    modifier = Modifier.weight(1f)
                                )
                                SettingChoiceChip(
                                    text = "Letter",
                                    icon = Icons.Default.Feed,
                                    isSelected = uiState.printSettings.paperSize.equals("Letter", ignoreCase = true),
                                    onClick = { onUpdatePaperSize("Letter") },
                                    modifier = Modifier.weight(1f)
                                )
                            }
                        }

                        Divider(color = CardBorder, thickness = 0.5.dp)

                        // Color Mode (Color / Grayscale)
                        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text(
                                text = "Color Output",
                                fontSize = 14.sp,
                                fontWeight = FontWeight.Medium,
                                color = TextPrimary
                            )
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(10.dp)
                            ) {
                                SettingChoiceChip(
                                    text = "Color",
                                    icon = Icons.Default.Palette,
                                    isSelected = uiState.printSettings.colorMode == "color",
                                    onClick = { onUpdateColorMode("color") },
                                    modifier = Modifier.weight(1f)
                                )
                                SettingChoiceChip(
                                    text = "Grayscale",
                                    icon = Icons.Default.InvertColors,
                                    isSelected = uiState.printSettings.colorMode == "grayscale",
                                    onClick = { onUpdateColorMode("grayscale") },
                                    modifier = Modifier.weight(1f)
                                )
                            }
                        }

                        // Page Range (for PDF documents)
                        if (uiState.selectedDocument?.isPdf == true) {
                            Divider(color = CardBorder, thickness = 0.5.dp)

                            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                Text(
                                    text = "Page Range (Optional)",
                                    fontSize = 14.sp,
                                    fontWeight = FontWeight.Medium,
                                    color = TextPrimary
                                )
                                OutlinedTextField(
                                    value = pageRangeText,
                                    onValueChange = {
                                        pageRangeText = it
                                        onUpdatePageRange(it.ifBlank { null })
                                    },
                                    placeholder = { Text("e.g. 1-3, 5 (leave blank for all)") },
                                    modifier = Modifier.fillMaxWidth(),
                                    shape = RoundedCornerShape(8.dp),
                                    singleLine = true,
                                    colors = OutlinedTextFieldDefaults.colors(
                                        focusedBorderColor = PrimaryBlue,
                                        unfocusedBorderColor = CardBorder
                                    )
                                )
                                Text(
                                    text = "Total document pages: ${uiState.selectedDocument.pageCount}",
                                    fontSize = 12.sp,
                                    color = TextSecondary
                                )
                            }
                        }
                    }
                }
            }

            // 4. Primary Submit Print Button
            item {
                val canPrint = uiState.selectedDocument != null && !uiState.isPrinting
                Button(
                    onClick = onSubmitPrint,
                    enabled = canPrint,
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(54.dp),
                    shape = RoundedCornerShape(12.dp),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = PrimaryBlue,
                        disabledContainerColor = CardBorder
                    )
                ) {
                    Icon(
                        imageVector = Icons.Default.Print,
                        contentDescription = null,
                        tint = if (canPrint) White else TextMuted,
                        modifier = Modifier.size(20.dp)
                    )
                    Spacer(modifier = Modifier.width(10.dp))
                    Text(
                        text = if (uiState.selectedDocument == null) {
                            "Select a Document to Print"
                        } else {
                            "Send Print Job to ${uiState.selectedPrinter?.name ?: "Canon G2010"}"
                        },
                        fontSize = 16.sp,
                        fontWeight = FontWeight.Bold,
                        color = if (canPrint) White else TextMuted
                    )
                }
            }
        }
    }

    // Print Progress & Status Dialog
    val showDialog = uiState.isPrinting || uiState.printSuccess || uiState.printError != null
    if (showDialog) {
        Dialog(
            onDismissRequest = {
                if (!uiState.isPrinting) onDismissDialog()
            },
            properties = DialogProperties(
                dismissOnBackPress = !uiState.isPrinting,
                dismissOnClickOutside = !uiState.isPrinting
            )
        ) {
            Card(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(16.dp),
                shape = RoundedCornerShape(16.dp),
                colors = CardDefaults.cardColors(containerColor = White),
                elevation = CardDefaults.cardElevation(defaultElevation = 6.dp)
            ) {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(24.dp),
                    horizontalAlignment = Alignment.CenterHorizontally
                ) {
                    when {
                        uiState.isPrinting -> {
                            Box(
                                modifier = Modifier
                                    .size(64.dp)
                                    .background(SkyBlue, CircleShape),
                                contentAlignment = Alignment.Center
                            ) {
                                CircularProgressIndicator(
                                    modifier = Modifier.size(36.dp),
                                    color = PrimaryBlue,
                                    strokeWidth = 3.dp
                                )
                            }
                            Spacer(modifier = Modifier.height(16.dp))
                            Text(
                                text = "Submitting Print Job",
                                fontSize = 17.sp,
                                fontWeight = FontWeight.Bold,
                                color = TextPrimary
                            )
                            Spacer(modifier = Modifier.height(8.dp))
                            Text(
                                text = uiState.printStatusMessage ?: "Uploading document...",
                                fontSize = 13.sp,
                                color = TextSecondary,
                                textAlign = TextAlign.Center
                            )
                            Spacer(modifier = Modifier.height(16.dp))
                            LinearProgressIndicator(
                                progress = { uiState.uploadProgress / 100f },
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .height(8.dp)
                                    .clip(RoundedCornerShape(4.dp)),
                                color = PrimaryBlue,
                                trackColor = SkyBlue,
                            )
                            Spacer(modifier = Modifier.height(6.dp))
                            Text(
                                text = "${uiState.uploadProgress}%",
                                fontSize = 12.sp,
                                color = TextSecondary,
                                fontWeight = FontWeight.SemiBold
                            )
                        }

                        uiState.printSuccess -> {
                            Box(
                                modifier = Modifier
                                    .size(64.dp)
                                    .background(GreenSuccessLight, CircleShape),
                                contentAlignment = Alignment.Center
                            ) {
                                Icon(
                                    imageVector = Icons.Default.CheckCircle,
                                    contentDescription = null,
                                    tint = GreenSuccess,
                                    modifier = Modifier.size(40.dp)
                                )
                            }
                            Spacer(modifier = Modifier.height(16.dp))
                            Text(
                                text = "Print Job Confirmed!",
                                fontSize = 18.sp,
                                fontWeight = FontWeight.Bold,
                                color = TextPrimary
                            )
                            Spacer(modifier = Modifier.height(8.dp))
                            Text(
                                text = uiState.printStatusMessage
                                    ?: "The Windows Spooler has successfully accepted the print job.",
                                fontSize = 13.sp,
                                color = TextSecondary,
                                textAlign = TextAlign.Center
                            )
                            Spacer(modifier = Modifier.height(20.dp))
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(10.dp)
                            ) {
                                OutlinedButton(
                                    onClick = onDismissDialog,
                                    modifier = Modifier.weight(1f),
                                    shape = RoundedCornerShape(8.dp)
                                ) {
                                    Text("Done")
                                }
                                Button(
                                    onClick = {
                                        onDismissDialog()
                                        onViewHistory()
                                    },
                                    modifier = Modifier.weight(1f),
                                    shape = RoundedCornerShape(8.dp),
                                    colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue)
                                ) {
                                    Text("View History")
                                }
                            }
                        }

                        uiState.printError != null -> {
                            Box(
                                modifier = Modifier
                                    .size(64.dp)
                                    .background(RedErrorLight, CircleShape),
                                contentAlignment = Alignment.Center
                            ) {
                                Icon(
                                    imageVector = Icons.Default.ErrorOutline,
                                    contentDescription = null,
                                    tint = RedError,
                                    modifier = Modifier.size(40.dp)
                                )
                            }
                            Spacer(modifier = Modifier.height(16.dp))
                            Text(
                                text = "Print Submission Failed",
                                fontSize = 18.sp,
                                fontWeight = FontWeight.Bold,
                                color = RedError
                            )
                            Spacer(modifier = Modifier.height(8.dp))
                            Text(
                                text = uiState.printError ?: "An unknown error occurred during printing.",
                                fontSize = 13.sp,
                                color = TextSecondary,
                                textAlign = TextAlign.Center
                            )
                            Spacer(modifier = Modifier.height(20.dp))
                            Button(
                                onClick = onDismissDialog,
                                modifier = Modifier.fillMaxWidth(),
                                shape = RoundedCornerShape(8.dp),
                                colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue)
                            ) {
                                Text("Dismiss")
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun PrinterOptionRow(
    printer: PrinterDto,
    isSelected: Boolean,
    onClick: () -> Unit
) {
    val borderColor = if (isSelected) PrimaryBlue else CardBorder
    val bgColor = if (isSelected) SkyBlueLight else White

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(10.dp))
            .background(bgColor)
            .border(if (isSelected) 1.5.dp else 1.dp, borderColor, RoundedCornerShape(10.dp))
            .clickable(onClick = onClick)
            .padding(12.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        RadioButton(
            selected = isSelected,
            onClick = onClick,
            colors = RadioButtonDefaults.colors(selectedColor = PrimaryBlue)
        )
        Spacer(modifier = Modifier.width(8.dp))
        Column(modifier = Modifier.weight(1f)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    text = printer.name,
                    fontSize = 14.sp,
                    fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium,
                    color = TextPrimary,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
                if (printer.isCanon) {
                    Spacer(modifier = Modifier.width(6.dp))
                    Box(
                        modifier = Modifier
                            .background(PrimaryBlue, RoundedCornerShape(4.dp))
                            .padding(horizontal = 6.dp, vertical = 2.dp)
                    ) {
                        Text(
                            text = "Canon G2010",
                            color = White,
                            fontSize = 10.sp,
                            fontWeight = FontWeight.Bold
                        )
                    }
                }
                if (printer.isDefault) {
                    Spacer(modifier = Modifier.width(6.dp))
                    Box(
                        modifier = Modifier
                            .background(BackgroundLight, RoundedCornerShape(4.dp))
                            .border(0.5.dp, TextSecondary, RoundedCornerShape(4.dp))
                            .padding(horizontal = 6.dp, vertical = 2.dp)
                    ) {
                        Text(
                            text = "Default",
                            color = TextSecondary,
                            fontSize = 10.sp,
                            fontWeight = FontWeight.Medium
                        )
                    }
                }
            }
            Spacer(modifier = Modifier.height(2.dp))
            Text(
                text = "Port: ${printer.port} • Status: ${printer.statusText.ifBlank { "Ready" }}",
                fontSize = 12.sp,
                color = TextSecondary
            )
        }
    }
}

@Composable
private fun SettingChoiceChip(
    text: String,
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    isSelected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    val borderColor = if (isSelected) PrimaryBlue else CardBorder
    val bgColor = if (isSelected) SkyBlueLight else White
    val contentColor = if (isSelected) PrimaryBlue else TextPrimary

    Row(
        modifier = modifier
            .clip(RoundedCornerShape(10.dp))
            .background(bgColor)
            .border(if (isSelected) 1.5.dp else 1.dp, borderColor, RoundedCornerShape(10.dp))
            .clickable(onClick = onClick)
            .padding(vertical = 10.dp, horizontal = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.Center
    ) {
        Icon(
            imageVector = icon,
            contentDescription = null,
            tint = contentColor,
            modifier = Modifier.size(18.dp)
        )
        Spacer(modifier = Modifier.width(8.dp))
        Text(
            text = text,
            fontSize = 13.sp,
            fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Normal,
            color = contentColor
        )
    }
}
