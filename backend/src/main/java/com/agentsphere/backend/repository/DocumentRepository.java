package com.agentsphere.backend.repository;

import com.agentsphere.backend.entity.Document;
import com.agentsphere.backend.enums.DocumentStatus;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface DocumentRepository extends JpaRepository<Document, String> {

    List<Document> findAllByUserIdOrderByCreatedAtDesc(Long userId);

    Optional<Document> findByDocumentIdAndUserId(
            String documentId,
            Long userId
    );

    boolean existsByDocumentIdAndUserIdAndStatus(
            String documentId,
            Long userId,
            DocumentStatus status
    );
}
