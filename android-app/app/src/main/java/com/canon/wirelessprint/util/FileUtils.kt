package com.canon.wirelessprint.util

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.provider.OpenableColumns
import com.canon.wirelessprint.data.api.ProgressRequestBody
import com.canon.wirelessprint.data.model.DocumentItem
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.asRequestBody
import java.io.File
import java.io.FileOutputStream

object FileUtils {

    fun getDocumentItem(context: Context, uri: Uri): DocumentItem {
        var name = "document"
        var sizeBytes = 0L

        // 1. Resolve filename and size from ContentResolver
        try {
            context.contentResolver.query(uri, null, null, null, null)?.use { cursor ->
                val nameIndex = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                val sizeIndex = cursor.getColumnIndex(OpenableColumns.SIZE)
                if (cursor.moveToFirst()) {
                    if (nameIndex != -1) name = cursor.getString(nameIndex) ?: "document"
                    if (sizeIndex != -1) sizeBytes = cursor.getLong(sizeIndex)
                }
            }
        } catch (_: Exception) {}

        // Fallback for file:// URIs or empty names
        if (name == "document" || name.isBlank()) {
            val lastSegment = uri.lastPathSegment
            if (!lastSegment.isNullOrBlank()) {
                name = lastSegment
            }
        }

        // 2. Resolve MIME type
        var mimeType = try { context.contentResolver.getType(uri) ?: "" } catch (_: Exception) { "" }
        if (mimeType.isBlank() || mimeType == "*/*") {
            val lower = name.lowercase()
            mimeType = when {
                lower.endsWith(".pdf") -> "application/pdf"
                lower.endsWith(".png") -> "image/png"
                lower.endsWith(".jpg") || lower.endsWith(".jpeg") -> "image/jpeg"
                lower.endsWith(".webp") -> "image/webp"
                else -> "application/octet-stream"
            }
        }

        // 3. Immediately copy shared content to internal cache
        // This guarantees immunity against ContentProvider permission expiration
        val cacheSubdir = File(context.cacheDir, "shared_docs").apply { mkdirs() }
        val sanitizedName = name.replace(Regex("[^a-zA-Z0-9._-]"), "_")
        val localFile = File(cacheSubdir, "doc_${System.currentTimeMillis()}_$sanitizedName")

        var copySuccess = false
        try {
            context.contentResolver.openInputStream(uri)?.use { input ->
                FileOutputStream(localFile).use { output ->
                    input.copyTo(output, bufferSize = 64 * 1024)
                }
            }
            if (localFile.exists() && localFile.length() > 0) {
                copySuccess = true
                sizeBytes = localFile.length()
            }
        } catch (_: Exception) {}

        val effectiveUri = if (copySuccess) Uri.fromFile(localFile) else uri

        // 4. Generate Page Count & Thumbnail
        var pageCount = 1
        var thumbnail: Bitmap? = null

        val isPdf = mimeType.equals("application/pdf", ignoreCase = true) || name.lowercase().endsWith(".pdf")

        if (isPdf) {
            pageCount = PdfUtils.getPdfPageCount(context, effectiveUri)
            thumbnail = PdfUtils.renderPdfThumbnail(context, effectiveUri, targetWidth = 320)
        } else if (mimeType.startsWith("image/") ||
            name.lowercase().endsWith(".png") ||
            name.lowercase().endsWith(".jpg") ||
            name.lowercase().endsWith(".jpeg") ||
            name.lowercase().endsWith(".webp")
        ) {
            try {
                val stream = if (copySuccess) localFile.inputStream() else context.contentResolver.openInputStream(uri)
                stream?.use { s ->
                    val options = BitmapFactory.Options().apply {
                        inSampleSize = 2 // downsample for memory efficiency
                    }
                    thumbnail = BitmapFactory.decodeStream(s, null, options)
                }
            } catch (_: Exception) {}
        }

        return DocumentItem(
            uri = effectiveUri,
            name = name,
            sizeBytes = sizeBytes,
            mimeType = mimeType,
            pageCount = pageCount,
            thumbnail = thumbnail,
            localFile = if (copySuccess) localFile else null
        )
    }

    fun createMultipartPart(
        context: Context,
        document: DocumentItem,
        onProgress: (percent: Int) -> Unit
    ): MultipartBody.Part {
        val targetFile = if (document.localFile != null && document.localFile.exists()) {
            document.localFile
        } else {
            val tempFile = File(context.cacheDir, "upload_${System.currentTimeMillis()}_${document.name}")
            document.uri?.let { u ->
                context.contentResolver.openInputStream(u)?.use { input ->
                    FileOutputStream(tempFile).use { output ->
                        input.copyTo(output, bufferSize = 64 * 1024)
                    }
                }
            }
            tempFile
        }

        val mediaType = document.mimeType.toMediaTypeOrNull() ?: "application/octet-stream".toMediaTypeOrNull()
        val fileRequestBody = targetFile.asRequestBody(mediaType)

        val progressBody = ProgressRequestBody(fileRequestBody) { written, total ->
            if (total > 0) {
                val pct = ((written * 100) / total).toInt()
                onProgress(pct.coerceIn(0, 100))
            }
        }

        return MultipartBody.Part.createFormData("file", document.name, progressBody)
    }
}
