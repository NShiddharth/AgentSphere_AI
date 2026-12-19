package com.agentsphere.backend.service.impl;

import com.agentsphere.backend.dto.external.AiUploadResponse;
import com.agentsphere.backend.dto.response.DocumentResponse;
import com.agentsphere.backend.entity.Document;
import com.agentsphere.backend.entity.User;
import com.agentsphere.backend.enums.DocumentStatus;
import com.agentsphere.backend.exception.AiServiceException;
import com.agentsphere.backend.exception.ResourceNotFoundException;
import com.agentsphere.backend.repository.DocumentRepository;
import com.agentsphere.backend.repository.UserRepository;
import com.agentsphere.backend.service.AiServiceClient;
import com.agentsphere.backend.service.DocumentService;

import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.multipart.MultipartFile;

import java.util.List;
import java.util.UUID;

@Service
public class DocumentServiceImpl implements DocumentService {

    private static final long MAX_FILE_SIZE = 10L * 1024 * 1024;

    private final DocumentRepository documentRepository;
    private final UserRepository userRepository;
    private final AiServiceClient aiServiceClient;
    private final TransactionTemplate transactionTemplate;

    public DocumentServiceImpl(
            DocumentRepository documentRepository,
            UserRepository userRepository,
            AiServiceClient aiServiceClient,
            TransactionTemplate transactionTemplate) {

        this.documentRepository = documentRepository;
        this.userRepository = userRepository;
        this.aiServiceClient = aiServiceClient;
        this.transactionTemplate = transactionTemplate;
    }

    @Override
    public DocumentResponse uploadDocument(
            MultipartFile file,
            Long userId) {

        validateFile(file);

        User user = userRepository.findById(userId)
                .orElseThrow(() ->
                        new ResourceNotFoundException("User not found"));

        Document pendingDocument = new Document();
        pendingDocument.setDocumentId(UUID.randomUUID().toString());
        pendingDocument.setUser(user);
        pendingDocument.setFilename(file.getOriginalFilename());
        pendingDocument.setPageCount(0);
        pendingDocument.setChunkCount(0);
        pendingDocument.setStatus(DocumentStatus.PENDING);

        transactionTemplate.executeWithoutResult(status ->
                documentRepository.save(pendingDocument));

        try {
            AiUploadResponse aiResponse = aiServiceClient.uploadDocument(
                    file.getBytes(),
                    file.getOriginalFilename(),
                    userId
            );

            validateAiResponse(aiResponse, userId);

            DocumentResponse result = transactionTemplate.execute(status -> {

                Document pending = documentRepository
                        .findByDocumentIdAndUserId(
                                pendingDocument.getDocumentId(),
                                userId
                        )
                        .orElseThrow(() ->
                                new ResourceNotFoundException(
                                        "Pending document record not found"));

                User documentOwner = userRepository.findById(userId)
                        .orElseThrow(() ->
                                new ResourceNotFoundException("User not found"));

                documentRepository.delete(pending);
                documentRepository.flush();

                Document activeDocument = new Document();
                activeDocument.setDocumentId(aiResponse.documentId());
                activeDocument.setUser(documentOwner);
                activeDocument.setFilename(aiResponse.filename());
                activeDocument.setPageCount(aiResponse.pageCount());
                activeDocument.setChunkCount(aiResponse.chunkCount());

                if (aiResponse.embedding() != null) {
                    activeDocument.setEmbeddingModel(
                            aiResponse.embedding().model());
                }

                activeDocument.setStatus(DocumentStatus.ACTIVE);

                return DocumentResponse.from(
                        documentRepository.save(activeDocument));
            });

            if (result == null) {
                throw new AiServiceException(
                        "Document registration failed");
            }

            return result;

        } catch (Exception exception) {

            transactionTemplate.executeWithoutResult(status -> {
                documentRepository
                        .findByDocumentIdAndUserId(
                                pendingDocument.getDocumentId(),
                                userId
                        )
                        .ifPresent(document -> {
                            document.setStatus(DocumentStatus.FAILED);
                            documentRepository.save(document);
                        });
            });

            if (exception instanceof RuntimeException runtimeException) {
                throw runtimeException;
            }

            throw new AiServiceException(
                    "Unable to process uploaded document",
                    exception
            );
        }
    }

    @Override
    public List<DocumentResponse> getUserDocuments(Long userId) {

        return documentRepository
                .findAllByUserIdOrderByCreatedAtDesc(userId)
                .stream()
                .map(DocumentResponse::from)
                .toList();
    }

    private void validateFile(MultipartFile file) {

        if (file == null || file.isEmpty()) {
            throw new IllegalArgumentException(
                    "Please select a PDF file");
        }

        if (file.getSize() > MAX_FILE_SIZE) {
            throw new IllegalArgumentException(
                    "PDF file cannot exceed 10 MB");
        }

        String filename = file.getOriginalFilename();

        if (filename == null
                || !filename.toLowerCase().endsWith(".pdf")) {
            throw new IllegalArgumentException(
                    "Only PDF files are supported");
        }
    }

    private void validateAiResponse(
            AiUploadResponse response,
            Long userId) {

        if (response == null
                || response.documentId() == null
                || response.filename() == null
                || response.filename().isBlank()
                || response.pageCount() == null
                || response.chunkCount() == null) {

            throw new AiServiceException(
                    "AI service returned incomplete document information");
        }

        try {
            UUID.fromString(response.documentId());
        } catch (IllegalArgumentException exception) {
            throw new AiServiceException(
                    "AI service returned an invalid document ID",
                    exception
            );
        }

        if (!String.valueOf(userId).equals(response.userId())) {
            throw new AiServiceException(
                    "AI service returned an unexpected document owner");
        }

        if (response.pageCount() < 1
                || response.chunkCount() < 1) {
            throw new AiServiceException(
                    "AI service returned invalid document metadata");
        }
    }
}
