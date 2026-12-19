package com.agentsphere.backend.dto.request;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public class MessageRequest {

    public static final int MAX_CONTENT_LENGTH = 10000;

    @NotBlank(message = "Message content is required")
    @Size(max = MAX_CONTENT_LENGTH, message = "Message content cannot exceed 10000 characters")
    private String content;

    public MessageRequest() {
    }

    public String getContent() {
        return content;
    }

    public void setContent(String content) {
        this.content = content;
    }
}
