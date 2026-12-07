package com.canon.wirelessprint.printservice

import android.os.Handler
import android.os.Looper
import android.print.PrintAttributes
import android.print.PrinterCapabilitiesInfo
import android.print.PrinterId
import android.print.PrinterInfo
import android.printservice.PrintService
import android.printservice.PrinterDiscoverySession
import com.canon.wirelessprint.CanonPrintApp
import kotlinx.coroutines.*

class CanonPrinterDiscoverySession(
    private val service: PrintService
) : PrinterDiscoverySession() {

    private val sessionScope = CoroutineScope(Dispatchers.IO + SupervisorJob())
    private val mainHandler = Handler(Looper.getMainLooper())
    private var trackingJob: Job? = null

    private val canonPrinterId: PrinterId by lazy {
        service.generatePrinterId("canon_g2010_series")
    }

    private fun buildCapabilities(printerId: PrinterId): PrinterCapabilitiesInfo {
        return PrinterCapabilitiesInfo.Builder(printerId)
            .addMediaSize(PrintAttributes.MediaSize.ISO_A4, true)
            .addMediaSize(PrintAttributes.MediaSize.NA_LETTER, false)
            .addResolution(PrintAttributes.Resolution("300dpi", "300 DPI", 300, 300), true)
            .setColorModes(
                PrintAttributes.COLOR_MODE_COLOR or PrintAttributes.COLOR_MODE_MONOCHROME,
                PrintAttributes.COLOR_MODE_COLOR
            )
            .setMinMargins(PrintAttributes.Margins.NO_MARGINS)
            .build()
    }

    private fun createCanonPrinterInfo(
        status: Int = PrinterInfo.STATUS_IDLE,
        description: String = "Windows USB Print Server (Canon G2010 series)"
    ): PrinterInfo {
        val caps = buildCapabilities(canonPrinterId)
        return PrinterInfo.Builder(canonPrinterId, "Canon PIXMA G2010", status)
            .setDescription(description)
            .setCapabilities(caps)
            .build()
    }

    override fun onStartPrinterDiscovery(priorityList: MutableList<PrinterId>) {
        // Immediately provide cached printer capabilities on Main thread
        // Zero-latency discovery: system print dialog populates instantly
        postToMain {
            if (!isDestroyed) {
                addPrinters(listOf(createCanonPrinterInfo()))
            }
        }

        // Asynchronously check backend in background with bounded timeout
        sessionScope.launch {
            checkPrinterAvailabilityAsync()
        }
    }

    override fun onStopPrinterDiscovery() {
        // No-op
    }

    override fun onValidatePrinters(printerIds: MutableList<PrinterId>) {
        postToMain {
            if (!isDestroyed && printerIds.contains(canonPrinterId)) {
                addPrinters(listOf(createCanonPrinterInfo()))
            }
        }
    }

    override fun onStartPrinterStateTracking(printerId: PrinterId) {
        // CRITICAL ROOT-CAUSE FIX:
        // When the user taps/selects the printer in GimBooks/system print dialog,
        // Android calls onStartPrinterStateTracking expecting printer capabilities immediately.
        // We immediately report the complete PrinterInfo on the Main thread so the print preview
        // and options render instantly without blocking or waiting for network round-trips.
        postToMain {
            if (!isDestroyed && printerId == canonPrinterId) {
                addPrinters(listOf(createCanonPrinterInfo()))
            }
        }

        // Check live printer status in background without delaying print options
        trackingJob?.cancel()
        trackingJob = sessionScope.launch {
            checkPrinterAvailabilityAsync()
        }
    }

    override fun onStopPrinterStateTracking(printerId: PrinterId) {
        trackingJob?.cancel()
        trackingJob = null
    }

    override fun onDestroy() {
        trackingJob?.cancel()
        sessionScope.cancel()
    }

    private suspend fun checkPrinterAvailabilityAsync() {
        try {
            val printRepo = CanonPrintApp.instance.printRepository
            val result = withTimeoutOrNull(2500) {
                printRepo.getPrinters()
            } ?: return

            result.fold(
                onSuccess = { resp ->
                    val canon = resp.printers.firstOrNull { it.isCanon }
                    val isReady = canon?.statusText?.equals("Ready", ignoreCase = true) ?: true
                    val status = if (isReady) PrinterInfo.STATUS_IDLE else PrinterInfo.STATUS_BUSY
                    val desc = if (canon != null) {
                        "Canon G2010 on ${canon.port} • Status: ${canon.statusText}"
                    } else {
                        "Canon G2010 series"
                    }

                    postToMain {
                        if (!isDestroyed) {
                            addPrinters(listOf(createCanonPrinterInfo(status, desc)))
                        }
                    }
                },
                onFailure = {
                    // Retain cached idle printer info
                }
            )
        } catch (_: Exception) {}
    }

    private inline fun postToMain(crossinline action: () -> Unit) {
        if (Looper.myLooper() == Looper.getMainLooper()) {
            action()
        } else {
            mainHandler.post { action() }
        }
    }
}
