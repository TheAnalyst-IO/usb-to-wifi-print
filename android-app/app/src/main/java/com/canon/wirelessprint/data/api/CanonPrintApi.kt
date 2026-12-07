package com.canon.wirelessprint.data.api

import okhttp3.MultipartBody
import okhttp3.RequestBody
import retrofit2.http.GET
import retrofit2.http.Multipart
import retrofit2.http.POST
import retrofit2.http.Part
import retrofit2.http.Path
import retrofit2.http.Query

interface CanonPrintApi {

    @GET("api/health")
    suspend fun getHealth(): HealthResponse

    @GET("api/printers")
    suspend fun getPrinters(): PrintersResponse

    @Multipart
    @POST("api/print")
    suspend fun submitPrintJob(
        @Part file: MultipartBody.Part,
        @Part("printer_name") printerName: RequestBody?,
        @Part("copies") copies: RequestBody,
        @Part("orientation") orientation: RequestBody,
        @Part("paper_size") paperSize: RequestBody,
        @Part("color_mode") colorMode: RequestBody,
        @Part("page_range") pageRange: RequestBody?
    ): PrintResponse

    @GET("api/jobs")
    suspend fun getJobs(@Query("limit") limit: Int = 50): JobsResponse

    @GET("api/jobs/{job_id}")
    suspend fun getJobStatus(@Path("job_id") jobId: String): PrintJobDto
}
