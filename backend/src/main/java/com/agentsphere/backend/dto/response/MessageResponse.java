package com.agentsphere.backend.dto.response;

import com.agentsphere.backend.entity.Message;

import java.time.LocalDateTime;

public record MessageResponse(
        Long id,
        Long conversationId,
        String senderRole,
        String content,
        LocalDateTime createdAt,
        LocalDateTime updatedAt
) {

    public static MessageResponse from(Message message) {
        return new MessageResponse(
                message.getId(),
                message.getConversation().getId(),
                message.getSenderRole().name(),
                message.getContent(),
                message.getCreatedAt(),
                message.getUpdatedAt()
        );
    }
}
