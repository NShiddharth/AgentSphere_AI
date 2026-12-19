package com.agentsphere.backend.service.impl;

import com.agentsphere.backend.dto.request.ConversationRequest;
import com.agentsphere.backend.dto.response.ConversationResponse;
import com.agentsphere.backend.entity.Conversation;
import com.agentsphere.backend.entity.User;
import com.agentsphere.backend.exception.ResourceNotFoundException;
import com.agentsphere.backend.repository.ConversationRepository;
import com.agentsphere.backend.repository.MessageRepository;
import com.agentsphere.backend.repository.UserRepository;
import com.agentsphere.backend.service.ConversationService;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;

@Service
@Transactional
public class ConversationServiceImpl implements ConversationService {

    private final ConversationRepository conversationRepository;
    private final MessageRepository messageRepository;
    private final UserRepository userRepository;

    public ConversationServiceImpl(
            ConversationRepository conversationRepository,
            MessageRepository messageRepository,
            UserRepository userRepository) {
        this.conversationRepository = conversationRepository;
        this.messageRepository = messageRepository;
        this.userRepository = userRepository;
    }

    @Override
    public ConversationResponse createConversation(
            Long userId,
            ConversationRequest request) {

        User userRef = userRepository.getReferenceById(userId);

        Conversation conversation = new Conversation();
        conversation.setTitle(request.getTitle().trim());
        conversation.setUser(userRef);

        Conversation savedConversation =
                conversationRepository.save(conversation);

        return ConversationResponse.from(savedConversation);
    }

    @Override
    @Transactional(readOnly = true)
    public List<ConversationResponse> getAllConversations(Long userId) {

        return conversationRepository
                .findAllByUserIdOrderByUpdatedAtDesc(userId)
                .stream()
                .map(ConversationResponse::from)
                .toList();
    }

    @Override
    @Transactional(readOnly = true)
    public ConversationResponse getConversation(Long id, Long userId) {

        Conversation conversation = findOwnedConversation(id, userId);

        return ConversationResponse.from(conversation);
    }

    @Override
    public ConversationResponse updateConversation(
            Long id,
            Long userId,
            ConversationRequest request) {

        Conversation conversation = findOwnedConversation(id, userId);

        conversation.setTitle(request.getTitle().trim());

        Conversation updatedConversation =
                conversationRepository.save(conversation);

        return ConversationResponse.from(updatedConversation);
    }

    @Override
    public void deleteConversation(Long id, Long userId) {

        Conversation conversation = findOwnedConversation(id, userId);

        messageRepository.deleteAllByConversationId(conversation.getId());
        conversationRepository.delete(conversation);
    }

    private Conversation findOwnedConversation(Long id, Long userId) {

        return conversationRepository.findByIdAndUserId(
                        id,
                        userId
                )
                .orElseThrow(() ->
                        new ResourceNotFoundException("Conversation not found")
                );
    }
}
