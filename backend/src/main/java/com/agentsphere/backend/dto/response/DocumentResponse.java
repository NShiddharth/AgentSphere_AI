package com.agentsphere.backend.dto.response;

import com.agentsphere.backend.entity.Document;
import com.agentsphere.backend.enums.DocumentStatus;

import java.time.LocalDateTime;

public record DocumentResponse(
        String documentId,
        String filename,
        Integer pageCount,
        Integer chunkCount,
        String embeddingModel,
        DocumentStatus status,
        LocalDateTime createdAt
) {
    public static DocumentResponse from(Document document) {
        return new DocumentResponse(
                document.getDocumentId(),
                document.getFilename(),
                document.getPageCount(),
                document.getChunkCount(),
                document.getEmbeddingModel(),
                document.getStatus(),
                document.getCreatedAt()
        );
    }
}
