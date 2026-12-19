package com.agentsphere.backend.service;

import com.agentsphere.backend.dto.response.DocumentResponse;
import org.springframework.web.multipart.MultipartFile;

import java.util.List;

public interface DocumentService {

    DocumentResponse uploadDocument(MultipartFile file, Long userId);

    List<DocumentResponse> getUserDocuments(Long userId);
}
