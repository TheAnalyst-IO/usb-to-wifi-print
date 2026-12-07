package com.canon.wirelessprint.ui.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.canon.wirelessprint.data.api.HealthResponse
import com.canon.wirelessprint.data.repository.PrintRepository
import com.canon.wirelessprint.data.repository.SettingsRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class SettingsUiState(
    val serverIp: String = SettingsRepository.DEFAULT_IP,
    val serverPort: String = SettingsRepository.DEFAULT_PORT.toString(),
    val isTesting: Boolean = false,
    val testResult: HealthResponse? = null,
    val testError: String? = null,
    val saveMessage: String? = null
)

class SettingsViewModel(
    private val settingsRepository: SettingsRepository,
    private val printRepository: PrintRepository
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        SettingsUiState(
            serverIp = settingsRepository.serverConfig.value.ip,
            serverPort = settingsRepository.serverConfig.value.port.toString()
        )
    )
    val uiState: StateFlow<SettingsUiState> = _uiState.asStateFlow()

    fun onIpChanged(newIp: String) {
        _uiState.value = _uiState.value.copy(serverIp = newIp, testResult = null, testError = null, saveMessage = null)
    }

    fun onPortChanged(newPort: String) {
        _uiState.value = _uiState.value.copy(serverPort = newPort, testResult = null, testError = null, saveMessage = null)
    }

    fun testConnection() {
        val ip = _uiState.value.serverIp.trim()
        val port = _uiState.value.serverPort.toIntOrNull() ?: 8765

        // Save temporarily to test against this target
        settingsRepository.saveConfig(ip, port)

        _uiState.value = _uiState.value.copy(isTesting = true, testResult = null, testError = null, saveMessage = null)

        viewModelScope.launch {
            printRepository.getHealth().fold(
                onSuccess = { health ->
                    _uiState.value = _uiState.value.copy(
                        isTesting = false,
                        testResult = health,
                        testError = null
                    )
                },
                onFailure = { error ->
                    _uiState.value = _uiState.value.copy(
                        isTesting = false,
                        testResult = null,
                        testError = error.message ?: "Failed to connect to print server."
                    )
                }
            )
        }
    }

    fun saveSettings() {
        val ip = _uiState.value.serverIp.trim()
        val port = _uiState.value.serverPort.toIntOrNull() ?: 8765
        settingsRepository.saveConfig(ip, port)
        _uiState.value = _uiState.value.copy(saveMessage = "Server settings saved successfully!")
    }

    fun resetDefaults() {
        _uiState.value = _uiState.value.copy(
            serverIp = SettingsRepository.DEFAULT_IP,
            serverPort = SettingsRepository.DEFAULT_PORT.toString(),
            testResult = null,
            testError = null,
            saveMessage = null
        )
        settingsRepository.saveConfig(SettingsRepository.DEFAULT_IP, SettingsRepository.DEFAULT_PORT)
    }

    class Factory(
        private val settingsRepo: SettingsRepository,
        private val printRepo: PrintRepository
    ) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T {
            return SettingsViewModel(settingsRepo, printRepo) as T
        }
    }
}
