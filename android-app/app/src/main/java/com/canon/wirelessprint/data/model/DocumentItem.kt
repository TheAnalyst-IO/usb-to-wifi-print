package com.canon.wirelessprint.data.model

import android.graphics.Bitmap
import android.net.Uri
import java.io.File

data class DocumentItem(
    val uri: Uri? = null,
    val name: String,
    val sizeBytes: Long,
    val mimeType: String,
    val pageCount: Int = 1,
    val thumbnail: Bitmap? = null,
    val localFile: File? = null
) {
    val isPdf: Boolean
        get() = mimeType.equals("application/pdf", ignoreCase = true) || name.endsWith(".pdf", ignoreCase = true)

    val formattedSize: String
        get() = when {
            sizeBytes < 1024 -> "$sizeBytes B"
            sizeBytes < 1024 * 1024 -> String.format("%.1f KB", sizeBytes / 1024.0)
            else -> String.format("%.2f MB", sizeBytes / (1024.0 * 1024.0))
        }
}
