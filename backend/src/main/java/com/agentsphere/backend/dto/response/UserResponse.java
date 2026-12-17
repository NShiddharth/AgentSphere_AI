package com.agentsphere.backend.dto.response;

import com.agentsphere.backend.entity.User;
import com.agentsphere.backend.security.UserPrincipal;
import java.time.LocalDateTime;

public record UserResponse(
        Long id,
        String fullName,
        String email,
        String role,
        LocalDateTime createdAt
) {
    public static UserResponse from(User user) {
        return new UserResponse(
                user.getId(),
                user.getFullName(),
                user.getEmail(),
                user.getRole().name(),
                user.getCreatedAt()
        );
    }

    public static UserResponse from(UserPrincipal principal) {
        return new UserResponse(
                principal.getId(),
                principal.getFullName(),
                principal.getEmail(),
                principal.getRole().name(),
                principal.getCreatedAt()
        );
    }
}