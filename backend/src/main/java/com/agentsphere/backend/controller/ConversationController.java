package com.agentsphere.backend.controller;

import com.agentsphere.backend.dto.request.ConversationRequest;
import com.agentsphere.backend.dto.response.ConversationResponse;
import com.agentsphere.backend.security.AuthenticatedUserResolver;
import com.agentsphere.backend.service.ConversationService;

import jakarta.validation.Valid;

import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/v1/conversations")
public class ConversationController {

    private final ConversationService conversationService;
    private final AuthenticatedUserResolver authenticatedUserResolver;

    public ConversationController(
            ConversationService conversationService,
            AuthenticatedUserResolver authenticatedUserResolver) {

        this.conversationService = conversationService;
        this.authenticatedUserResolver = authenticatedUserResolver;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public ConversationResponse createConversation(
            @Valid @RequestBody ConversationRequest request,
            Authentication authentication) {

        Long userId = authenticatedUserResolver.resolvePrincipal(authentication).getId();

        return conversationService.createConversation(userId, request);
    }

    @GetMapping
    public List<ConversationResponse> getAllConversations(
            Authentication authentication) {

        Long userId = authenticatedUserResolver.resolvePrincipal(authentication).getId();

        return conversationService.getAllConversations(userId);
    }

    @GetMapping("/{id}")
    public ConversationResponse getConversation(
            @PathVariable Long id,
            Authentication authentication) {

        Long userId = authenticatedUserResolver.resolvePrincipal(authentication).getId();

        return conversationService.getConversation(id, userId);
    }

    @PutMapping("/{id}")
    public ConversationResponse updateConversation(
            @PathVariable Long id,
            @Valid @RequestBody ConversationRequest request,
            Authentication authentication) {

        Long userId = authenticatedUserResolver.resolvePrincipal(authentication).getId();

        return conversationService.updateConversation(
                id,
                userId,
                request
        );
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void deleteConversation(
            @PathVariable Long id,
            Authentication authentication) {

        Long userId = authenticatedUserResolver.resolvePrincipal(authentication).getId();

        conversationService.deleteConversation(id, userId);
    }
}
