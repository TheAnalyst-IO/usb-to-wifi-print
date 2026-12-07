package com.canon.wirelessprint.ui.viewmodel

import android.content.Context
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.canon.wirelessprint.data.api.HealthResponse
import com.canon.wirelessprint.data.api.PrintJobDto
import com.canon.wirelessprint.data.api.PrinterDto
import com.canon.wirelessprint.data.model.DocumentItem
import com.canon.wirelessprint.data.model.PrintSettings
import com.canon.wirelessprint.data.repository.PrintRepository
import com.canon.wirelessprint.util.FileUtils
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class PrintUiState(
    val isConnecting: Boolean = false,
    val isConnected: Boolean = false,
    val healthInfo: HealthResponse? = null,
    val printers: List<PrinterDto> = emptyList(),
    val selectedPrinter: PrinterDto? = null,
    val selectedDocument: DocumentItem? = null,
    val printSettings: PrintSettings = PrintSettings(),
    val recentJobs: List<PrintJobDto> = emptyList(),
    val isPrinting: Boolean = false,
    val uploadProgress: Int = 0,
    val printStatusMessage: String? = null,
    val printSuccess: Boolean = false,
    val printError: String? = null,
    val globalError: String? = null
)

class PrintViewModel(
    private val printRepository: PrintRepository
) : ViewModel() {

    private val _uiState = MutableStateFlow(PrintUiState())
    val uiState: StateFlow<PrintUiState> = _uiState.asStateFlow()

    private var pollingJob: Job? = null

    init {
        refreshAll()
    }

    fun refreshAll() {
        checkHealthAndPrinters()
        loadRecentJobs()
    }

    fun checkHealthAndPrinters() {
        _uiState.value = _uiState.value.copy(isConnecting = true, globalError = null)
        viewModelScope.launch {
            printRepository.getHealth().fold(
                onSuccess = { health ->
                    _uiState.value = _uiState.value.copy(
                        isConnecting = false,
                        isConnected = true,
                        healthInfo = health,
                        globalError = null
                    )
                    loadPrinters()
                },
                onFailure = { error ->
                    _uiState.value = _uiState.value.copy(
                        isConnecting = false,
                        isConnected = false,
                        globalError = "Cannot reach print bridge. Verify Wi-Fi and server IP."
                    )
                }
            )
        }
    }

    fun loadPrinters() {
        viewModelScope.launch {
            printRepository.getPrinters().fold(
                onSuccess = { resp ->
                    val canon = resp.printers.firstOrNull { it.isCanon }
                    val defaultP = resp.printers.firstOrNull { it.isDefault }
                    val initialSelection = canon ?: defaultP ?: resp.printers.firstOrNull()

                    _uiState.value = _uiState.value.copy(
                        printers = resp.printers,
                        selectedPrinter = initialSelection,
                        printSettings = _uiState.value.printSettings.copy(
                            printerName = initialSelection?.name ?: ""
                        )
                    )
                },
                onFailure = { err ->
                    _uiState.value = _uiState.value.copy(
                        globalError = "Failed to fetch printers: ${err.message}"
                    )
                }
            )
        }
    }

    fun loadRecentJobs() {
        viewModelScope.launch {
            printRepository.getJobs(limit = 50).fold(
                onSuccess = { resp ->
                    _uiState.value = _uiState.value.copy(recentJobs = resp.jobs)
                },
                onFailure = { /* silent or handled */ }
            )
        }
    }

    fun selectDocument(document: DocumentItem) {
        _uiState.value = _uiState.value.copy(
            selectedDocument = document,
            printSuccess = false,
            printError = null,
            printStatusMessage = null
        )
    }

    fun clearSelectedDocument() {
        _uiState.value = _uiState.value.copy(
            selectedDocument = null,
            printSuccess = false,
            printError = null,
            printStatusMessage = null
        )
    }

    fun selectPrinter(printer: PrinterDto) {
        _uiState.value = _uiState.value.copy(
            selectedPrinter = printer,
            printSettings = _uiState.value.printSettings.copy(printerName = printer.name)
        )
    }

    fun updateCopies(copies: Int) {
        val safe = copies.coerceIn(1, 99)
        _uiState.value = _uiState.value.copy(
            printSettings = _uiState.value.printSettings.copy(copies = safe)
        )
    }

    fun updateOrientation(orientation: String) {
        _uiState.value = _uiState.value.copy(
            printSettings = _uiState.value.printSettings.copy(orientation = orientation)
        )
    }

    fun updatePaperSize(paperSize: String) {
        _uiState.value = _uiState.value.copy(
            printSettings = _uiState.value.printSettings.copy(paperSize = paperSize)
        )
    }

    fun updateColorMode(colorMode: String) {
        _uiState.value = _uiState.value.copy(
            printSettings = _uiState.value.printSettings.copy(colorMode = colorMode)
        )
    }

    fun updatePageRange(range: String?) {
        _uiState.value = _uiState.value.copy(
            printSettings = _uiState.value.printSettings.copy(pageRange = range)
        )
    }

    fun submitPrint(context: Context) {
        val doc = _uiState.value.selectedDocument ?: return
        val settings = _uiState.value.printSettings

        _uiState.value = _uiState.value.copy(
            isPrinting = true,
            uploadProgress = 0,
            printStatusMessage = "Preparing document for upload...",
            printSuccess = false,
            printError = null
        )

        viewModelScope.launch {
            try {
                val filePart = FileUtils.createMultipartPart(context, doc) { pct ->
                    _uiState.value = _uiState.value.copy(
                        uploadProgress = pct,
                        printStatusMessage = "Uploading document: $pct%"
                    )
                }

                _uiState.value = _uiState.value.copy(printStatusMessage = "Submitting to Windows Print Spooler...")

                printRepository.submitPrintJob(filePart, settings).fold(
                    onSuccess = { response ->
                        if (response.success) {
                            _uiState.value = _uiState.value.copy(
                                printStatusMessage = "Job accepted (ID: ${response.jobId.take(8)}...). Awaiting Windows Spooler..."
                            )
                            pollJobStatus(response.jobId)
                        } else {
                            _uiState.value = _uiState.value.copy(
                                isPrinting = false,
                                printError = response.message
                            )
                        }
                    },
                    onFailure = { err ->
                        _uiState.value = _uiState.value.copy(
                            isPrinting = false,
                            printError = "Submission failed: ${err.message}"
                        )
                    }
                )

            } catch (e: Exception) {
                _uiState.value = _uiState.value.copy(
                    isPrinting = false,
                    printError = "File processing error: ${e.message}"
                )
            }
        }
    }

    private fun pollJobStatus(jobId: String) {
        pollingJob?.cancel()
        pollingJob = viewModelScope.launch {
            var attempts = 0
            while (attempts < 60) { // Poll for up to 60 seconds
                delay(1000)
                attempts++
                printRepository.getJobStatus(jobId).fold(
                    onSuccess = { job ->
                        when (job.status.lowercase()) {
                            "spooled", "completed" -> {
                                _uiState.value = _uiState.value.copy(
                                    isPrinting = false,
                                    printSuccess = true,
                                    printStatusMessage = "Job confirmed & spooled to ${job.printerName}!"
                                )
                                loadRecentJobs()
                                return@launch
                            }
                            "failed" -> {
                                _uiState.value = _uiState.value.copy(
                                    isPrinting = false,
                                    printError = "Printing failed: ${job.errorMessage ?: "Unknown spooler error"}"
                                )
                                loadRecentJobs()
                                return@launch
                            }
                            else -> {
                                _uiState.value = _uiState.value.copy(
                                    printStatusMessage = "Spooling status: ${job.status.uppercase()}"
                                )
                            }
                        }
                    },
                    onFailure = {
                        // Keep polling
                    }
                )
            }
            _uiState.value = _uiState.value.copy(
                isPrinting = false,
                printStatusMessage = "Job queued. Check Job History for physical completion."
            )
            loadRecentJobs()
        }
    }

    fun dismissPrintDialog() {
        _uiState.value = _uiState.value.copy(
            isPrinting = false,
            printSuccess = false,
            printError = null,
            printStatusMessage = null
        )
    }

    class Factory(
        private val printRepo: PrintRepository
    ) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T {
            return PrintViewModel(printRepo) as T
        }
    }
}
