package com.agentsphere.backend.dto.external;

import com.fasterxml.jackson.annotation.JsonProperty;

public record AiSourceResponse(

        @JsonProperty("document_id")
        String documentId,

        String filename,

        @JsonProperty("page_number")
        Integer pageNumber,

        @JsonProperty("chunk_index")
        Integer chunkIndex
) {
}
