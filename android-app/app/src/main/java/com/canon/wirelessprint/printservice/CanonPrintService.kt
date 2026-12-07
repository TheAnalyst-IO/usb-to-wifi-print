package com.canon.wirelessprint.printservice

import android.os.Handler
import android.os.Looper
import android.print.PrintAttributes
import android.printservice.PrintJob
import android.printservice.PrintService
import android.printservice.PrinterDiscoverySession
import com.canon.wirelessprint.CanonPrintApp
import com.canon.wirelessprint.data.model.PrintSettings
import kotlinx.coroutines.*
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.asRequestBody
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.util.concurrent.ConcurrentHashMap

class CanonPrintService : PrintService() {

    private val serviceScope = CoroutineScope(Dispatchers.IO + SupervisorJob())
    private val mainHandler = Handler(Looper.getMainLooper())
    private val activeJobs = ConcurrentHashMap<String, Job>()
    private val processingJobIds = ConcurrentHashMap.newKeySet<String>()

    override fun onCreatePrinterDiscoverySession(): PrinterDiscoverySession {
        return CanonPrinterDiscoverySession(this)
    }

    override fun onPrintJobQueued(printJob: PrintJob) {
        val jobIdStr = printJob.id.toString()

        // 1. Prevent duplicate submissions
        if (!processingJobIds.add(jobIdStr)) {
            return
        }

        // 2. Start the job on the Main thread
        if (!printJob.isQueued) {
            processingJobIds.remove(jobIdStr)
            return
        }

        val started = printJob.start()
        if (!started) {
            processingJobIds.remove(jobIdStr)
            return
        }

        // 3. Launch heavy I/O, file copying and network transmission in background coroutine
        val job = serviceScope.launch {
            processPrintJobAsync(printJob)
        }
        activeJobs[jobIdStr] = job
    }

    override fun onRequestCancelPrintJob(printJob: PrintJob) {
        val jobIdStr = printJob.id.toString()
        activeJobs[jobIdStr]?.cancel()
        activeJobs.remove(jobIdStr)
        processingJobIds.remove(jobIdStr)

        postToMain {
            if (!printJob.isCompleted && !printJob.isFailed && !printJob.isCancelled) {
                printJob.cancel()
            }
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        serviceScope.cancel()
        activeJobs.clear()
        processingJobIds.clear()
    }

    private suspend fun processPrintJobAsync(printJob: PrintJob) {
        val jobIdStr = printJob.id.toString()
        var tempPdf: File? = null

        try {
            val pfd = printJob.document.data
            if (pfd == null) {
                postJobFailure(printJob, "Android Print Spooler provided no document data.")
                return
            }

            // Copy the document stream emitted by Android's print spooler
            tempPdf = File(cacheDir, "service_job_${System.currentTimeMillis()}.pdf")
            try {
                FileInputStream(pfd.fileDescriptor).use { input ->
                    FileOutputStream(tempPdf).use { output ->
                        input.copyTo(output, bufferSize = 64 * 1024)
                    }
                }
            } catch (e: Exception) {
                postJobFailure(printJob, "Failed to read document stream: ${e.message}")
                return
            }

            if (!tempPdf.exists() || tempPdf.length() == 0L) {
                postJobFailure(printJob, "Empty print payload received from Android.")
                return
            }

            // Extract print attributes safely
            val copies = printJob.info.copies.coerceIn(1, 99)
            val attributes = printJob.info.attributes
            val mediaSize = attributes.mediaSize
            val isPortrait = mediaSize?.isPortrait ?: true
            val orientation = if (isPortrait) "portrait" else "landscape"
            val isLetter = mediaSize == PrintAttributes.MediaSize.NA_LETTER
            val paperSize = if (isLetter) "letter" else "a4"
            val isMono = attributes.colorMode == PrintAttributes.COLOR_MODE_MONOCHROME
            val colorMode = if (isMono) "grayscale" else "color"

            val targetPrinter = "Canon G2010 series"

            val printSettings = PrintSettings(
                printerName = targetPrinter,
                copies = copies,
                orientation = orientation,
                paperSize = paperSize,
                colorMode = colorMode
            )

            // Prepare multipart payload
            val mediaType = "application/pdf".toMediaTypeOrNull()
            val requestBody = tempPdf.asRequestBody(mediaType)
            val filePart = MultipartBody.Part.createFormData(
                "file",
                printJob.info.label ?: "print_service_doc.pdf",
                requestBody
            )

            val printRepo = CanonPrintApp.instance.printRepository

            // Submit to Windows FastAPI print bridge
            val submitResult = printRepo.submitPrintJob(filePart, printSettings)
            submitResult.fold(
                onSuccess = { response ->
                    if (response.success) {
                        // Poll Windows spooler confirmation
                        var attempts = 0
                        var isConfirmed = false
                        while (attempts < 60 && !isConfirmed && currentCoroutineContext().isActive) {
                            delay(1000)
                            attempts++
                            printRepo.getJobStatus(response.jobId).fold(
                                onSuccess = { job ->
                                    when (job.status.lowercase()) {
                                        "spooled", "completed" -> {
                                            isConfirmed = true
                                            postJobComplete(printJob)
                                        }
                                        "failed" -> {
                                            isConfirmed = true
                                            postJobFailure(printJob, "Spooler error: ${job.errorMessage ?: "Print failed"}")
                                        }
                                        else -> { /* Still in progress */ }
                                    }
                                },
                                onFailure = { /* Retry next interval */ }
                            )
                        }

                        if (!isConfirmed && currentCoroutineContext().isActive) {
                            // If polling timed out but bridge accepted job, mark complete on Main thread
                            postJobComplete(printJob)
                        }
                    } else {
                        postJobFailure(printJob, response.message)
                    }
                },
                onFailure = { err ->
                    val serverIp = CanonPrintApp.instance.settingsRepository.serverConfig.value.ip
                    postJobFailure(printJob, "Cannot reach Windows Print Bridge at $serverIp:8765: ${err.message}")
                }
            )

        } catch (e: CancellationException) {
            postJobCancel(printJob)
        } catch (e: Exception) {
            postJobFailure(printJob, "Print service error: ${e.message}")
        } finally {
            try { tempPdf?.delete() } catch (_: Exception) {}
            activeJobs.remove(jobIdStr)
            processingJobIds.remove(jobIdStr)
        }
    }

    private fun postJobComplete(printJob: PrintJob) {
        postToMain {
            if (printJob.isStarted) {
                printJob.complete()
            }
        }
    }

    private fun postJobFailure(printJob: PrintJob, errorMsg: String) {
        postToMain {
            if (!printJob.isCompleted && !printJob.isFailed && !printJob.isCancelled) {
                printJob.fail(errorMsg)
            }
        }
    }

    private fun postJobCancel(printJob: PrintJob) {
        postToMain {
            if (!printJob.isCompleted && !printJob.isFailed && !printJob.isCancelled) {
                printJob.cancel()
            }
        }
    }

    private inline fun postToMain(crossinline action: () -> Unit) {
        if (Looper.myLooper() == Looper.getMainLooper()) {
            action()
        } else {
            mainHandler.post { action() }
        }
    }
}
