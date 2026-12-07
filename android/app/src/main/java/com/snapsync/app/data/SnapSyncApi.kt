package com.snapsync.app.data

import com.google.gson.annotations.SerializedName
import java.util.concurrent.TimeUnit
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import retrofit2.http.Field
import retrofit2.http.FormUrlEncoded
import retrofit2.http.GET
import retrofit2.http.Multipart
import retrofit2.http.POST
import retrofit2.http.Part
import okhttp3.MultipartBody
import okhttp3.RequestBody

/** Mirrors GET /api/v1/health — {"status": "ok", "service": "SnapSync"} */
data class HealthResponse(
    @SerializedName("status") val status: String,
    @SerializedName("service") val service: String,
)

/** Mirrors POST /api/v1/photos success body. */
data class UploadResponse(
    @SerializedName("success") val success: Boolean,
    @SerializedName("photo_id") val photoId: String,
    @SerializedName("filename") val filename: String,
    @SerializedName("original_filename") val originalFilename: String,
    @SerializedName("checksum") val checksum: String,
    @SerializedName("size") val size: Long,
    @SerializedName("duplicate") val duplicate: Boolean = false,
)

/** Mirrors POST /api/v1/files success body (any file type). */
data class FileUploadResponse(
    @SerializedName("success") val success: Boolean,
    @SerializedName("file_id") val fileId: String,
    @SerializedName("filename") val filename: String,
    @SerializedName("original_filename") val originalFilename: String,
    @SerializedName("checksum") val checksum: String,
    @SerializedName("size") val size: Long,
    @SerializedName("content_type") val contentType: String,
    @SerializedName("duplicate") val duplicate: Boolean = false,
)

interface SnapSyncApi {

    @GET("api/v1/health")
    suspend fun health(): HealthResponse

    @Multipart
    @POST("api/v1/photos")
    suspend fun uploadPhoto(
        @Part file: MultipartBody.Part,
        @Part("device_id") deviceId: RequestBody?,
    ): UploadResponse

    @Multipart
    @POST("api/v1/files")
    suspend fun uploadFile(
        @Part file: MultipartBody.Part,
        @Part("device_id") deviceId: RequestBody?,
    ): FileUploadResponse
}

/** Builds a one-off Retrofit service for the user-configured base URL. */
object ApiClient {

    fun service(baseUrl: String): SnapSyncApi {
        val okHttp = OkHttpClient.Builder()
            .connectTimeout(10, TimeUnit.SECONDS)
            .readTimeout(60, TimeUnit.SECONDS)
            .writeTimeout(120, TimeUnit.SECONDS)
            .build()
        return Retrofit.Builder()
            .baseUrl(baseUrl)
            .client(okHttp)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(SnapSyncApi::class.java)
    }
}
