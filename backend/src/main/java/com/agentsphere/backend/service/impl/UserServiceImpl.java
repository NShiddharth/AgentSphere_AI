
package com.agentsphere.backend.service.impl;

import com.agentsphere.backend.entity.User;
import com.agentsphere.backend.enums.Role;
import com.agentsphere.backend.exception.BadRequestException;
import com.agentsphere.backend.exception.DuplicateResourceException;
import com.agentsphere.backend.repository.UserRepository;
import com.agentsphere.backend.service.UserService;

import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.nio.charset.StandardCharsets;
import java.util.Optional;

@Service
@Transactional
public class UserServiceImpl implements UserService {

    private static final int MAX_FULL_NAME_LENGTH = 100;
    private static final int MIN_PASSWORD_LENGTH = 8;
    private static final int BCRYPT_MAX_PASSWORD_BYTES = 72;

    private final UserRepository userRepository;
    private final PasswordEncoder passwordEncoder;

    public UserServiceImpl(
            UserRepository userRepository,
            PasswordEncoder passwordEncoder) {
        this.userRepository = userRepository;
        this.passwordEncoder = passwordEncoder;
    }

    @Override
    public User registerUser(User user) {
        if (user == null) {
            throw new BadRequestException("User payload is required");
        }

        String normalizedFullName = normalizeAndValidateFullName(user.getFullName());
        String normalizedEmail = normalizeAndValidateEmail(user.getEmail());
        String rawPassword = user.getPasswordHash();

        validatePassword(rawPassword);

        if (userRepository.existsByEmail(normalizedEmail)) {
            throw new DuplicateResourceException("Email is already registered");
        }

        user.setFullName(normalizedFullName);
        user.setEmail(normalizedEmail);
        user.setPasswordHash(
                passwordEncoder.encode(rawPassword)
        );

        user.setRole(Role.USER);
        user.setEnabled(true);

        return userRepository.save(user);
    }

    private String normalizeAndValidateFullName(String fullName) {
        if (fullName == null) {
            throw new BadRequestException("Full name is required");
        }

        String trimmed = fullName.trim();
        if (trimmed.isEmpty()) {
            throw new BadRequestException("Full name is required");
        }
        if (trimmed.length() > MAX_FULL_NAME_LENGTH) {
            throw new BadRequestException("Full name cannot exceed 100 characters");
        }

        return trimmed;
    }

    private String normalizeAndValidateEmail(String email) {
        if (email == null) {
            throw new BadRequestException("Email is required");
        }

        String normalized = email.trim().toLowerCase();
        if (normalized.isEmpty()) {
            throw new BadRequestException("Email is required");
        }

        return normalized;
    }

    private void validatePassword(String rawPassword) {
        if (rawPassword == null || rawPassword.isBlank()) {
            throw new BadRequestException("Password is required");
        }
        if (rawPassword.length() < MIN_PASSWORD_LENGTH) {
            throw new BadRequestException("Password must contain at least 8 characters");
        }
        if (rawPassword.getBytes(StandardCharsets.UTF_8).length > BCRYPT_MAX_PASSWORD_BYTES) {
            throw new BadRequestException("Password cannot exceed 72 UTF-8 bytes");
        }
    }

    @Override
    @Transactional(readOnly = true)
    public Optional<User> findByEmail(String email) {
        return userRepository.findByEmail(email);
    }

    @Override
    @Transactional(readOnly = true)
    public boolean existsByEmail(String email) {
        return userRepository.existsByEmail(email);
    }
}
