package com.canon.wirelessprint

import android.app.Application
import com.canon.wirelessprint.data.repository.PrintRepository
import com.canon.wirelessprint.data.repository.SettingsRepository

class CanonPrintApp : Application() {

    lateinit var settingsRepository: SettingsRepository
        private set

    lateinit var printRepository: PrintRepository
        private set

    override fun onCreate() {
        super.onCreate()
        instance = this
        settingsRepository = SettingsRepository(this)
        printRepository = PrintRepository(settingsRepository)
    }

    companion object {
        lateinit var instance: CanonPrintApp
            private set
    }
}
