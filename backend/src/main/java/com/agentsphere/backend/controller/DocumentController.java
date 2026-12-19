package com.agentsphere.backend.controller;

import com.agentsphere.backend.dto.response.DocumentResponse;
import com.agentsphere.backend.security.AuthenticatedUserResolver;
import com.agentsphere.backend.service.DocumentService;

import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

import java.util.List;

@RestController
@RequestMapping("/api/v1/documents")
public class DocumentController {

    private final DocumentService documentService;
    private final AuthenticatedUserResolver authenticatedUserResolver;

    public DocumentController(
            DocumentService documentService,
            AuthenticatedUserResolver authenticatedUserResolver) {

        this.documentService = documentService;
        this.authenticatedUserResolver = authenticatedUserResolver;
    }

    @PostMapping(
            value = "/upload",
            consumes = "multipart/form-data"
    )
    @ResponseStatus(HttpStatus.CREATED)
    public DocumentResponse uploadDocument(
            @RequestParam("file") MultipartFile file,
            Authentication authentication) {

        Long userId = authenticatedUserResolver
                .resolvePrincipal(authentication)
                .getId();

        return documentService.uploadDocument(file, userId);
    }

    @GetMapping
    public List<DocumentResponse> getUserDocuments(
            Authentication authentication) {

        Long userId = authenticatedUserResolver
                .resolvePrincipal(authentication)
                .getId();

        return documentService.getUserDocuments(userId);
    }
}
