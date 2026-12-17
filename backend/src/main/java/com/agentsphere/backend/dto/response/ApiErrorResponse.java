package com.agentsphere.backend.dto.response;

import org.springframework.http.HttpStatusCode;

import java.time.Instant;

public record ApiErrorResponse(
        Instant timestamp,
        int status,
        String error,
        String path
) {

    public static ApiErrorResponse of(HttpStatusCode statusCode, String message, String path) {
        String safeError = (message == null || message.isBlank())
                ? "Request failed"
                : message;
        String safePath = (path == null) ? "" : path;

        return new ApiErrorResponse(
                Instant.now(),
                statusCode.value(),
                safeError,
                safePath
        );
    }
}
