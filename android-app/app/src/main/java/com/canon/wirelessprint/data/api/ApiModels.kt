package com.canon.wirelessprint.data.api

import com.google.gson.annotations.SerializedName

data class HealthResponse(
    @SerializedName("status") val status: String,
    @SerializedName("version") val version: String,
    @SerializedName("uptime_seconds") val uptimeSeconds: Double,
    @SerializedName("host_ip") val hostIp: String,
    @SerializedName("port") val port: Int,
    @SerializedName("memory_mb") val memoryMb: Double,
    @SerializedName("cpu_percent") val cpuPercent: Double,
    @SerializedName("canon_detected") val canonDetected: Boolean,
    @SerializedName("canon_printer_name") val canonPrinterName: String?,
    @SerializedName("default_printer") val defaultPrinter: String?,
    @SerializedName("total_printers") val totalPrinters: Int,
    @SerializedName("active_jobs_count") val activeJobsCount: Int
)

data class PrintersResponse(
    @SerializedName("printers") val printers: List<PrinterDto>,
    @SerializedName("default_printer") val defaultPrinter: String,
    @SerializedName("canon_detected") val canonDetected: Boolean,
    @SerializedName("canon_printer_name") val canonPrinterName: String?,
    @SerializedName("total_printers") val totalPrinters: Int
)

data class PrinterDto(
    @SerializedName("name") val name: String,
    @SerializedName("driver") val driver: String,
    @SerializedName("port") val port: String,
    @SerializedName("is_default") val isDefault: Boolean,
    @SerializedName("is_canon") val isCanon: Boolean,
    @SerializedName("status_code") val statusCode: Int,
    @SerializedName("status_text") val statusText: String,
    @SerializedName("job_count") val jobCount: Int,
    @SerializedName("capabilities") val capabilities: PrinterCapabilitiesDto?
)

data class PrinterCapabilitiesDto(
    @SerializedName("supports_color") val supportsColor: Boolean = true,
    @SerializedName("supports_orientation") val supportsOrientation: Boolean = true,
    @SerializedName("supports_a4") val supportsA4: Boolean = true,
    @SerializedName("supports_hardware_copies") val supportsHardwareCopies: Boolean = false
)

data class PrintResponse(
    @SerializedName("success") val success: Boolean,
    @SerializedName("job_id") val jobId: String,
    @SerializedName("status") val status: String,
    @SerializedName("printer_name") val printerName: String,
    @SerializedName("document_name") val documentName: String,
    @SerializedName("copies") val copies: Int,
    @SerializedName("paper_size") val paperSize: String,
    @SerializedName("message") val message: String
)

data class JobsResponse(
    @SerializedName("jobs") val jobs: List<PrintJobDto>,
    @SerializedName("total") val total: Int
)

data class PrintJobDto(
    @SerializedName("job_id") val jobId: String,
    @SerializedName("status") val status: String, // accepted, processing, spooled, completed, failed
    @SerializedName("printer_name") val printerName: String,
    @SerializedName("document_name") val documentName: String,
    @SerializedName("file_type") val fileType: String,
    @SerializedName("file_size_bytes") val fileSizeBytes: Long,
    @SerializedName("copies") val copies: Int,
    @SerializedName("orientation") val orientation: String,
    @SerializedName("paper_size") val paperSize: String,
    @SerializedName("color_mode") val colorMode: String,
    @SerializedName("page_range") val pageRange: String?,
    @SerializedName("total_pages") val totalPages: Int,
    @SerializedName("spooler_job_id") val spoolerJobId: Int?,
    @SerializedName("created_at") val createdAt: Double,
    @SerializedName("updated_at") val updatedAt: Double,
    @SerializedName("completed_at") val completedAt: Double?,
    @SerializedName("error_message") val errorMessage: String?,
    @SerializedName("file_path") val filePath: String?
)
