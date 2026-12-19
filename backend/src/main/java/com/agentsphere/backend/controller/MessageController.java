package com.agentsphere.backend.controller;

import com.agentsphere.backend.dto.request.MessageRequest;
import com.agentsphere.backend.dto.response.MessageResponse;
import com.agentsphere.backend.security.AuthenticatedUserResolver;
import com.agentsphere.backend.service.MessageService;

import jakarta.validation.Valid;

import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/v1/conversations/{conversationId}/messages")
public class MessageController {

    private final MessageService messageService;
    private final AuthenticatedUserResolver authenticatedUserResolver;

    public MessageController(
            MessageService messageService,
            AuthenticatedUserResolver authenticatedUserResolver) {
        this.messageService = messageService;
        this.authenticatedUserResolver = authenticatedUserResolver;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public MessageResponse createMessage(
            @PathVariable Long conversationId,
            @Valid @RequestBody MessageRequest request,
            Authentication authentication) {

        Long userId = authenticatedUserResolver.resolvePrincipal(authentication).getId();

        return messageService.createMessage(conversationId, userId, request);
    }

    @GetMapping
    public List<MessageResponse> getMessages(
            @PathVariable Long conversationId,
            Authentication authentication) {

        Long userId = authenticatedUserResolver.resolvePrincipal(authentication).getId();

        return messageService.getMessagesByConversation(conversationId, userId);
    }
}
