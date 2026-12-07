package com.canon.wirelessprint.data.model

data class PrintSettings(
    val printerName: String = "",
    val copies: Int = 1,
    val orientation: String = "portrait", // "portrait" | "landscape"
    val paperSize: String = "a4",         // "a4" | "letter"
    val colorMode: String = "color",       // "color" | "grayscale"
    val pageRange: String? = null
)
