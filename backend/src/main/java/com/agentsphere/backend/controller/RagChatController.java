package com.agentsphere.backend.controller;

import com.agentsphere.backend.dto.request.AskRequest;
import com.agentsphere.backend.dto.response.AskResponse;
import com.agentsphere.backend.security.AuthenticatedUserResolver;
import com.agentsphere.backend.service.RagChatService;

import jakarta.validation.Valid;

import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/v1/conversations")
public class RagChatController {

    private final RagChatService ragChatService;
    private final AuthenticatedUserResolver authenticatedUserResolver;

    public RagChatController(
            RagChatService ragChatService,
            AuthenticatedUserResolver authenticatedUserResolver) {

        this.ragChatService = ragChatService;
        this.authenticatedUserResolver = authenticatedUserResolver;
    }

    @PostMapping("/{conversationId}/ask")
    public AskResponse askQuestion(
            @PathVariable Long conversationId,
            @Valid @RequestBody AskRequest request,
            Authentication authentication) {

        Long userId = authenticatedUserResolver
                .resolvePrincipal(authentication)
                .getId();

        return ragChatService.askQuestion(
                conversationId,
                userId,
                request
        );
    }
}
