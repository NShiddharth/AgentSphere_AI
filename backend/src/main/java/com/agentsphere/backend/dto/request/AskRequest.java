package com.agentsphere.backend.dto.request;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record AskRequest(

        @NotBlank(message = "Question is required")
        @Size(max = 2000, message = "Question cannot exceed 2000 characters")
        String question,

        String documentId,

        @Min(value = 1, message = "topK must be at least 1")
        @Max(value = 20, message = "topK cannot exceed 20")
        Integer topK

) {
    public int resolvedTopK() {
        return topK == null ? 5 : topK;
    }
}
