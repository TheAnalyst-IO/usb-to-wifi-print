package com.canon.wirelessprint

import android.net.Uri
import com.canon.wirelessprint.data.api.*
import com.canon.wirelessprint.data.model.DocumentItem
import com.canon.wirelessprint.data.model.PrintSettings
import com.google.gson.Gson
import org.junit.Assert.*
import org.junit.Test
import java.io.File

class ApiModelsTest {

    private val gson = Gson()

    @Test
    fun testHealthResponseDeserialization() {
        val json = """
            {
                "status": "healthy",
                "version": "1.0.0",
                "uptime_seconds": 123.4,
                "host_ip": "192.168.1.37",
                "port": 8765,
                "memory_mb": 45.2,
                "cpu_percent": 0.5,
                "canon_detected": true,
                "canon_printer_name": "Canon G2010 series",
                "default_printer": "Canon G2010 series",
                "total_printers": 3,
                "active_jobs_count": 0
            }
        """.trimIndent()

        val resp = gson.fromJson(json, HealthResponse::class.java)
        assertEquals("healthy", resp.status)
        assertEquals("1.0.0", resp.version)
        assertEquals("192.168.1.37", resp.hostIp)
        assertEquals(8765, resp.port)
        assertTrue(resp.canonDetected)
        assertEquals("Canon G2010 series", resp.canonPrinterName)
        assertEquals("Canon G2010 series", resp.defaultPrinter)
        assertEquals(3, resp.totalPrinters)
        assertEquals(0, resp.activeJobsCount)
    }

    @Test
    fun testPrintersResponseDeserialization() {
        val json = """
            {
                "printers": [
                    {
                        "name": "Canon G2010 series",
                        "driver": "Canon G2010 series",
                        "port": "USB002",
                        "is_default": true,
                        "is_canon": true,
                        "status_code": 0,
                        "status_text": "Ready",
                        "job_count": 0,
                        "capabilities": {
                            "supports_color": true,
                            "supports_orientation": true,
                            "supports_a4": true,
                            "supports_hardware_copies": false
                        }
                    }
                ],
                "default_printer": "Canon G2010 series",
                "canon_detected": true,
                "canon_printer_name": "Canon G2010 series",
                "total_printers": 1
            }
        """.trimIndent()

        val resp = gson.fromJson(json, PrintersResponse::class.java)
        assertEquals(1, resp.printers.size)
        val printer = resp.printers[0]
        assertEquals("Canon G2010 series", printer.name)
        assertEquals("USB002", printer.port)
        assertTrue(printer.isDefault)
        assertTrue(printer.isCanon)
        assertEquals("Ready", printer.statusText)
        assertNotNull(printer.capabilities)
        assertTrue(printer.capabilities!!.supportsColor)
        assertTrue(printer.capabilities!!.supportsA4)
    }

    @Test
    fun testPrintResponseDeserialization() {
        val json = """
            {
                "success": true,
                "job_id": "job-abc-123",
                "status": "accepted",
                "printer_name": "Canon G2010 series",
                "document_name": "invoice.pdf",
                "copies": 2,
                "paper_size": "A4",
                "message": "Job accepted and queued for Windows Spooler"
            }
        """.trimIndent()

        val resp = gson.fromJson(json, PrintResponse::class.java)
        assertTrue(resp.success)
        assertEquals("job-abc-123", resp.jobId)
        assertEquals("accepted", resp.status)
        assertEquals("Canon G2010 series", resp.printerName)
        assertEquals("invoice.pdf", resp.documentName)
        assertEquals(2, resp.copies)
        assertEquals("A4", resp.paperSize)
    }

    @Test
    fun testJobsResponseDeserialization() {
        val json = """
            {
                "jobs": [
                    {
                        "job_id": "job-xyz-789",
                        "status": "spooled",
                        "printer_name": "Canon G2010 series",
                        "document_name": "photo.jpg",
                        "file_type": "jpg",
                        "file_size_bytes": 204800,
                        "copies": 1,
                        "orientation": "portrait",
                        "paper_size": "A4",
                        "color_mode": "color",
                        "page_range": null,
                        "total_pages": 1,
                        "spooler_job_id": 14,
                        "created_at": 1711200000.0,
                        "updated_at": 1711200002.0,
                        "completed_at": 1711200005.0,
                        "error_message": null,
                        "file_path": null
                    }
                ],
                "total": 1
            }
        """.trimIndent()

        val resp = gson.fromJson(json, JobsResponse::class.java)
        assertEquals(1, resp.total)
        assertEquals(1, resp.jobs.size)
        val job = resp.jobs[0]
        assertEquals("job-xyz-789", job.jobId)
        assertEquals("spooled", job.status)
        assertEquals("photo.jpg", job.documentName)
        assertEquals(14, job.spoolerJobId)
    }

    @Test
    fun testPrintSettingsDefaults() {
        val settings = PrintSettings()
        assertEquals(1, settings.copies)
        assertEquals("portrait", settings.orientation)
        assertEquals("a4", settings.paperSize.lowercase())
        assertEquals("color", settings.colorMode)
        assertNull(settings.pageRange)
    }

    @Test
    fun testDocumentItemHelpers() {
        val pdfDoc = DocumentItem(
            uri = null,
            name = "GimBooks_Invoice_104.pdf",
            sizeBytes = 250 * 1024,
            mimeType = "application/pdf",
            pageCount = 2,
            thumbnail = null
        )
        assertTrue(pdfDoc.isPdf)
        assertEquals("250.0 KB", pdfDoc.formattedSize)

        val imageDoc = DocumentItem(
            uri = null,
            name = "receipt.jpg",
            sizeBytes = 2 * 1024 * 1024,
            mimeType = "image/jpeg",
            pageCount = 1,
            thumbnail = null
        )
        assertFalse(imageDoc.isPdf)
        assertEquals("2.00 MB", imageDoc.formattedSize)
    }
}
