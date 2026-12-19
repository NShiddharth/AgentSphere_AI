package com.agentsphere.backend.service;

import com.agentsphere.backend.dto.request.MessageRequest;
import com.agentsphere.backend.dto.response.MessageResponse;

import java.util.List;

public interface MessageService {

    MessageResponse createMessage(
            Long conversationId,
            Long userId,
            MessageRequest request
    );

    // Trusted internal service method for persisting AI-generated responses.
    MessageResponse createAssistantMessage(
            Long conversationId,
            Long userId,
            String content
    );

    List<MessageResponse> getMessagesByConversation(
            Long conversationId,
            Long userId
    );
}
