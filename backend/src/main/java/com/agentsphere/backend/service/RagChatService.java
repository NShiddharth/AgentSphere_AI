package com.agentsphere.backend.service;

import com.agentsphere.backend.dto.external.AiAskResponse;
import com.agentsphere.backend.dto.external.AiSourceResponse;
import com.agentsphere.backend.dto.request.AskRequest;
import com.agentsphere.backend.dto.request.MessageRequest;
import com.agentsphere.backend.dto.response.AskResponse;
import com.agentsphere.backend.dto.response.MessageResponse;
import com.agentsphere.backend.dto.response.SourceCitationResponse;
import com.agentsphere.backend.entity.Document;
import com.agentsphere.backend.enums.DocumentStatus;
import com.agentsphere.backend.exception.ResourceNotFoundException;
import com.agentsphere.backend.repository.ConversationRepository;
import com.agentsphere.backend.repository.DocumentRepository;

import org.springframework.stereotype.Service;

import java.util.List;
import java.util.Objects;

@Service
public class RagChatService {

    private final ConversationRepository conversationRepository;
    private final DocumentRepository documentRepository;
    private final MessageService messageService;
    private final AiServiceClient aiServiceClient;

    public RagChatService(
            ConversationRepository conversationRepository,
            DocumentRepository documentRepository,
            MessageService messageService,
            AiServiceClient aiServiceClient) {

        this.conversationRepository = conversationRepository;
        this.documentRepository = documentRepository;
        this.messageService = messageService;
        this.aiServiceClient = aiServiceClient;
    }

    public AskResponse askQuestion(
            Long conversationId,
            Long userId,
            AskRequest request) {

        if (request == null) {
            throw new IllegalArgumentException("Question request is required");
        }

        String question = request.question().trim();

        if (question.isEmpty()) {
            throw new IllegalArgumentException("Question is required");
        }

        conversationRepository
                .findByIdAndUserId(conversationId, userId)
                .orElseThrow(() ->
                        new ResourceNotFoundException("Conversation not found"));

        String documentId = request.documentId();

        if (documentId != null && !documentId.isBlank()) {

            Document document = documentRepository
                    .findByDocumentIdAndUserId(documentId.trim(), userId)
                    .orElseThrow(() ->
                            new ResourceNotFoundException("Document not found"));

            if (document.getStatus() != DocumentStatus.ACTIVE) {
                throw new IllegalArgumentException(
                        "The selected document is not ready for questions"
                );
            }

            documentId = document.getDocumentId();

        } else {
            documentId = null;
        }

        MessageRequest messageRequest = new MessageRequest();
        messageRequest.setContent(question);

        MessageResponse userMessage = messageService.createMessage(
                conversationId,
                userId,
                messageRequest
        );

        AiAskResponse aiResponse = aiServiceClient.askQuestion(
                question,
                documentId,
                request.resolvedTopK(),
                userId
        );

        MessageResponse assistantMessage =
                messageService.createAssistantMessage(
                        conversationId,
                        userId,
                        aiResponse.answer()
                );

        List<SourceCitationResponse> sources =
                aiResponse.sources() == null
                        ? List.of()
                        : aiResponse.sources()
                                .stream()
                                .filter(Objects::nonNull)
                                .map(this::toSourceCitation)
                                .toList();

        return new AskResponse(
                question,
                aiResponse.answer(),
                aiResponse.model(),
                aiResponse.documentId(),
                sources,
                userMessage,
                assistantMessage
        );
    }

    private SourceCitationResponse toSourceCitation(
            AiSourceResponse source) {

        return new SourceCitationResponse(
                source.documentId(),
                source.filename(),
                source.pageNumber(),
                source.chunkIndex()
        );
    }
}
