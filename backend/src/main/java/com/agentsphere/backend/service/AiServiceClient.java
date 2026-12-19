package com.agentsphere.backend.service;

import com.agentsphere.backend.dto.external.AiAskRequest;
import com.agentsphere.backend.dto.external.AiAskResponse;
import com.agentsphere.backend.dto.external.AiUploadResponse;
import com.agentsphere.backend.exception.AiServiceException;
import com.agentsphere.backend.exception.BadRequestException;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

public class AiServiceClient {

    private final RestClient restClient;
    private final String internalToken;

    public AiServiceClient(
            RestClient.Builder restClientBuilder,
            @Value("${app.ai-service.base-url:http://localhost:5000/api/v1}")
            String baseUrl,
            @Value("${app.ai-service.internal-token:}")
            String internalToken) {

        this.restClient = restClientBuilder
                .baseUrl(baseUrl)
                .build();

        this.internalToken = internalToken;
    }

    public AiUploadResponse uploadDocument(
            byte[] fileBytes,
            String filename,
            Long userId) {

        validateConfiguration();

        if (fileBytes == null || fileBytes.length == 0) {
            throw new BadRequestException("PDF file is empty");
        }

        if (filename == null || filename.isBlank()) {
            throw new BadRequestException("Filename is required");
        }

        MultiValueMap<String, Object> body = new LinkedMultiValueMap<>();

        ByteArrayResource fileResource = new ByteArrayResource(fileBytes) {
            @Override
            public String getFilename() {
                return filename;
            }
        };

        body.add("file", fileResource);

        try {
            AiUploadResponse response = restClient.post()
                    .uri("/documents/upload")
                    .contentType(MediaType.MULTIPART_FORM_DATA)
                    .header("X-Internal-Service-Token", internalToken)
                    .header("X-User-Id", userId.toString())
                    .body(body)
                    .retrieve()
                    .body(AiUploadResponse.class);

            if (response == null || response.documentId() == null) {
                throw new AiServiceException(
                        "AI service returned an invalid upload response"
                );
            }

            return response;

        } catch (RestClientResponseException exception) {
            throw mapDownstreamError(exception, "Document upload");

        } catch (RestClientException exception) {
            throw new AiServiceException(
                    "Document upload to AI service failed",
                    exception
            );
        }
    }

    public AiAskResponse askQuestion(
            String question,
            String documentId,
            Integer topK,
            Long userId) {

        validateConfiguration();

        AiAskRequest request = new AiAskRequest(
                question,
                documentId,
                topK,
                userId.toString()
        );

        try {
            AiAskResponse response = restClient.post()
                    .uri("/documents/ask")
                    .contentType(MediaType.APPLICATION_JSON)
                    .header("X-Internal-Service-Token", internalToken)
                    .header("X-User-Id", userId.toString())
                    .body(request)
                    .retrieve()
                    .body(AiAskResponse.class);

            if (response == null || response.answer() == null) {
                throw new AiServiceException(
                        "AI service returned an invalid answer response"
                );
            }

            return response;

        } catch (RestClientResponseException exception) {
            throw mapDownstreamError(exception, "AI question processing");

        } catch (RestClientException exception) {
            throw new AiServiceException(
                    "AI question processing failed",
                    exception
            );
        }
    }

    private RuntimeException mapDownstreamError(
            RestClientResponseException exception,
            String operation) {

        HttpStatusCode status = exception.getStatusCode();

        if (status.is4xxClientError()) {
            if (status.value() == 401 || status.value() == 403) {
                return new AiServiceException(
                        "AI service authentication failed",
                        exception
                );
            }

            String message = "AI service rejected the request";

            if (status.value() == 400) {
                message = "AI service rejected the uploaded file or request";
            }

            return new BadRequestException(message);
        }

        return new AiServiceException(
                operation + " failed because the AI service returned an error",
                exception
        );
    }

    private void validateConfiguration() {
        if (internalToken == null || internalToken.isBlank()) {
            throw new AiServiceException(
                    "AI service internal authentication is not configured"
            );
        }
    }
}