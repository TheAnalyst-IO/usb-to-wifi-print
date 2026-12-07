package com.canon.wirelessprint.data.repository

import com.canon.wirelessprint.data.api.CanonPrintApi
import com.canon.wirelessprint.data.api.HealthResponse
import com.canon.wirelessprint.data.api.JobsResponse
import com.canon.wirelessprint.data.api.PrintJobDto
import com.canon.wirelessprint.data.api.PrintResponse
import com.canon.wirelessprint.data.api.PrintersResponse
import com.canon.wirelessprint.data.model.PrintSettings
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit

class PrintRepository(
    private val settingsRepository: SettingsRepository
) {

    private var currentBaseUrl: String = ""
    private var cachedApi: CanonPrintApi? = null
    private var cachedFastApi: CanonPrintApi? = null

    private fun getApi(): CanonPrintApi {
        val baseUrl = settingsRepository.getBaseUrl()
        if (cachedApi != null && currentBaseUrl == baseUrl) {
            return cachedApi!!
        }

        val logging = HttpLoggingInterceptor().apply {
            level = HttpLoggingInterceptor.Level.NONE
        }

        val okHttpClient = OkHttpClient.Builder()
            .connectTimeout(10, TimeUnit.SECONDS)
            .readTimeout(60, TimeUnit.SECONDS)
            .writeTimeout(60, TimeUnit.SECONDS)
            .addInterceptor { chain ->
                val request = chain.request().newBuilder()
                    .addHeader("X-Print-PIN", "1234") // Backend default PIN for transparent auth
                    .build()
                chain.proceed(request)
            }
            .addInterceptor(logging)
            .build()

        val retrofit = Retrofit.Builder()
            .baseUrl(baseUrl)
            .client(okHttpClient)
            .addConverterFactory(GsonConverterFactory.create())
            .build()

        currentBaseUrl = baseUrl
        val api = retrofit.create(CanonPrintApi::class.java)
        cachedApi = api
        return api
    }

    private fun getFastApi(): CanonPrintApi {
        val baseUrl = settingsRepository.getBaseUrl()
        if (cachedFastApi != null && currentBaseUrl == baseUrl) {
            return cachedFastApi!!
        }

        val okHttpClient = OkHttpClient.Builder()
            .connectTimeout(3, TimeUnit.SECONDS)
            .readTimeout(3, TimeUnit.SECONDS)
            .writeTimeout(3, TimeUnit.SECONDS)
            .addInterceptor { chain ->
                val request = chain.request().newBuilder()
                    .addHeader("X-Print-PIN", "1234")
                    .build()
                chain.proceed(request)
            }
            .build()

        val retrofit = Retrofit.Builder()
            .baseUrl(baseUrl)
            .client(okHttpClient)
            .addConverterFactory(GsonConverterFactory.create())
            .build()

        val api = retrofit.create(CanonPrintApi::class.java)
        cachedFastApi = api
        return api
    }

    suspend fun getHealth(): Result<HealthResponse> = withContext(Dispatchers.IO) {
        runCatching { getFastApi().getHealth() }
    }

    suspend fun getPrinters(): Result<PrintersResponse> = withContext(Dispatchers.IO) {
        runCatching { getFastApi().getPrinters() }
    }

    suspend fun submitPrintJob(
        filePart: MultipartBody.Part,
        settings: PrintSettings
    ): Result<PrintResponse> = withContext(Dispatchers.IO) {
        runCatching {
            val textPlain = "text/plain".toMediaTypeOrNull()

            val printerPart = if (settings.printerName.isNotBlank()) {
                settings.printerName.toRequestBody(textPlain)
            } else null

            val copiesPart = settings.copies.toString().toRequestBody(textPlain)
            val orientationPart = settings.orientation.toRequestBody(textPlain)
            val paperSizePart = settings.paperSize.toRequestBody(textPlain)
            val colorModePart = settings.colorMode.toRequestBody(textPlain)
            val pageRangePart = settings.pageRange?.takeIf { it.isNotBlank() }?.toRequestBody(textPlain)

            getApi().submitPrintJob(
                file = filePart,
                printerName = printerPart,
                copies = copiesPart,
                orientation = orientationPart,
                paperSize = paperSizePart,
                colorMode = colorModePart,
                pageRange = pageRangePart
            )
        }
    }

    suspend fun getJobs(limit: Int = 50): Result<JobsResponse> = withContext(Dispatchers.IO) {
        runCatching { getFastApi().getJobs(limit) }
    }

    suspend fun getJobStatus(jobId: String): Result<PrintJobDto> = withContext(Dispatchers.IO) {
        runCatching { getFastApi().getJobStatus(jobId) }
    }
}
