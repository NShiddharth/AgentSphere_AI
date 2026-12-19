package com.agentsphere.backend.dto.external;

import com.fasterxml.jackson.annotation.JsonProperty;

public record AiEmbeddingInfo(
        String model,
        Integer dimensions,
        String device
) {
}
