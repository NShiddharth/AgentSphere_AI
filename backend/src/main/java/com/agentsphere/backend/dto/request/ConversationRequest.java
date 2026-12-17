package com.agentsphere.backend.dto.request;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public class ConversationRequest {

    @NotBlank(message = "Conversation title is required")
    @Size(max = 150, message = "Conversation title cannot exceed 150 characters")
    private String title;

    public ConversationRequest() {
    }

    public String getTitle() {
        return title;
    }

    public void setTitle(String title) {
        this.title = title;
    }
}
