package com.agentsphere.backend.dto.external;

import com.fasterxml.jackson.annotation.JsonProperty;

public record AiUploadResponse(

        @JsonProperty("document_id")
        String documentId,

        @JsonProperty("user_id")
        String userId,

        String filename,

        @JsonProperty("page_count")
        Integer pageCount,

        @JsonProperty("chunk_count")
        Integer chunkCount,

        AiEmbeddingInfo embedding
) {
}
