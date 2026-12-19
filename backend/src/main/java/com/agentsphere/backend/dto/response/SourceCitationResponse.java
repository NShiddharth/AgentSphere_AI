package com.agentsphere.backend.dto.response;

public record SourceCitationResponse(
        String documentId,
        String filename,
        Integer pageNumber,
        Integer chunkIndex
) {
}
