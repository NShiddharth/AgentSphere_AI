package com.agentsphere.backend.service;

import com.agentsphere.backend.dto.request.ConversationRequest;
import com.agentsphere.backend.dto.response.ConversationResponse;

import java.util.List;

public interface ConversationService {

    ConversationResponse createConversation(
            Long userId,
            ConversationRequest request
    );

    List<ConversationResponse> getAllConversations(Long userId);

    ConversationResponse getConversation(Long id, Long userId);

    ConversationResponse updateConversation(
            Long id,
            Long userId,
            ConversationRequest request
    );

    void deleteConversation(Long id, Long userId);
}
