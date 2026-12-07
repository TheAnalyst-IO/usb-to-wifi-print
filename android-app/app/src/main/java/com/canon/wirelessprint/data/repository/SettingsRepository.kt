package com.canon.wirelessprint.data.repository

import android.content.Context
import android.content.SharedPreferences
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

data class ServerConfig(
    val ip: String,
    val port: Int
) {
    val baseUrl: String
        get() = "http://$ip:$port/"
}

class SettingsRepository(context: Context) {

    private val prefs: SharedPreferences = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

    private val _serverConfig = MutableStateFlow(loadConfig())
    val serverConfig: StateFlow<ServerConfig> = _serverConfig.asStateFlow()

    private fun loadConfig(): ServerConfig {
        val ip = prefs.getString(KEY_SERVER_IP, DEFAULT_IP) ?: DEFAULT_IP
        val port = prefs.getInt(KEY_SERVER_PORT, DEFAULT_PORT)
        return ServerConfig(ip.trim(), port)
    }

    fun saveConfig(ip: String, port: Int) {
        val cleanIp = ip.trim().removePrefix("http://").removePrefix("https://").trimEnd('/')
        prefs.edit()
            .putString(KEY_SERVER_IP, cleanIp)
            .putInt(KEY_SERVER_PORT, port)
            .apply()

        _serverConfig.value = ServerConfig(cleanIp, port)
    }

    fun getBaseUrl(): String = _serverConfig.value.baseUrl

    companion object {
        private const val PREFS_NAME = "canon_wireless_print_prefs"
        private const val KEY_SERVER_IP = "key_server_ip"
        private const val KEY_SERVER_PORT = "key_server_port"
        const val DEFAULT_IP = "192.168.1.37"
        const val DEFAULT_PORT = 8765
    }
}
