package com.agentsphere.backend.dto.response;

import java.util.List;

public record AskResponse(
        String question,
        String answer,
        String model,
        String documentId,
        List<SourceCitationResponse> sources,
        MessageResponse userMessage,
        MessageResponse assistantMessage
) {
}
