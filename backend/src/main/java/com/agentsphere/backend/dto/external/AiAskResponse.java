package com.agentsphere.backend.dto.external;

import com.fasterxml.jackson.annotation.JsonProperty;

import java.util.List;

public record AiAskResponse(

        String question,

        String answer,

        String model,

        @JsonProperty("document_id")
        String documentId,

        List<AiSourceResponse> sources
) {
}
