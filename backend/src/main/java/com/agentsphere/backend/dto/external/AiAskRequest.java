package com.agentsphere.backend.dto.external;

import com.fasterxml.jackson.annotation.JsonProperty;

public record AiAskRequest(

        String question,

        @JsonProperty("document_id")
        String documentId,

        @JsonProperty("top_k")
        Integer topK,

        @JsonProperty("user_id")
        String userId
) {
}
