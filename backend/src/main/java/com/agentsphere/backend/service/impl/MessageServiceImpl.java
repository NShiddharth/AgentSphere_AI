package com.agentsphere.backend.service.impl;

import com.agentsphere.backend.dto.request.MessageRequest;
import com.agentsphere.backend.dto.response.MessageResponse;
import com.agentsphere.backend.entity.Conversation;
import com.agentsphere.backend.entity.Message;
import com.agentsphere.backend.enums.MessageRole;
import com.agentsphere.backend.exception.BadRequestException;
import com.agentsphere.backend.exception.ResourceNotFoundException;
import com.agentsphere.backend.repository.ConversationRepository;
import com.agentsphere.backend.repository.MessageRepository;
import com.agentsphere.backend.service.MessageService;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;

@Service
@Transactional
public class MessageServiceImpl implements MessageService {

    private final MessageRepository messageRepository;
    private final ConversationRepository conversationRepository;

    public MessageServiceImpl(
            MessageRepository messageRepository,
            ConversationRepository conversationRepository) {
        this.messageRepository = messageRepository;
        this.conversationRepository = conversationRepository;
    }

    @Override
    public MessageResponse createMessage(
            Long conversationId,
            Long userId,
            MessageRequest request) {

        String rawContent = (request != null) ? request.getContent() : null;
        return saveMessage(conversationId, userId, rawContent, MessageRole.USER);
    }

    @Override
    public MessageResponse createAssistantMessage(
            Long conversationId,
            Long userId,
            String content) {

        return saveMessage(conversationId, userId, content, MessageRole.ASSISTANT);
    }

    private MessageResponse saveMessage(
            Long conversationId,
            Long userId,
            String rawContent,
            MessageRole senderRole) {

        if (rawContent == null) {
            throw new BadRequestException("Message content is required");
        }

        String normalizedContent = rawContent.trim();
        if (normalizedContent.isEmpty()) {
            throw new BadRequestException("Message content is required");
        }
        if (normalizedContent.length() > MessageRequest.MAX_CONTENT_LENGTH) {
            throw new BadRequestException("Message content cannot exceed 10000 characters");
        }

        Conversation conversation = conversationRepository
                .findByIdAndUserId(conversationId, userId)
                .orElseThrow(() -> new ResourceNotFoundException("Conversation not found"));

        Message message = new Message();
        message.setConversation(conversation);
        message.setSenderRole(senderRole);
        message.setContent(normalizedContent);

        Message savedMessage = messageRepository.save(message);

        conversation.touch();
        conversationRepository.save(conversation);

        return MessageResponse.from(savedMessage);
    }

    @Override
    @Transactional(readOnly = true)
    public List<MessageResponse> getMessagesByConversation(
            Long conversationId,
            Long userId) {

        if (!conversationRepository.existsByIdAndUserId(conversationId, userId)) {
            throw new ResourceNotFoundException("Conversation not found");
        }

        return messageRepository
                .findAllByConversationIdOrderByCreatedAtAscIdAsc(conversationId)
                .stream()
                .map(MessageResponse::from)
                .toList();
    }
}
