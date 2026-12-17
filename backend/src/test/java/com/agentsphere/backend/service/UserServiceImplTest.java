package com.agentsphere.backend.service;

import com.agentsphere.backend.entity.User;
import com.agentsphere.backend.enums.Role;
import com.agentsphere.backend.exception.BadRequestException;
import com.agentsphere.backend.exception.DuplicateResourceException;
import com.agentsphere.backend.repository.UserRepository;
import com.agentsphere.backend.service.impl.UserServiceImpl;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.security.crypto.password.PasswordEncoder;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class UserServiceImplTest {

    @Mock
    private UserRepository userRepository;

    @Mock
    private PasswordEncoder passwordEncoder;

    @InjectMocks
    private UserServiceImpl userService;

    @Test
    void registerUser_trimsFullNameAndNormalizesEmail() {
        User user = new User();
        user.setFullName("  Ada Lovelace  ");
        user.setEmail("  Ada@Example.COM ");
        user.setPasswordHash("StrongPass123");

        when(userRepository.existsByEmail("ada@example.com")).thenReturn(false);
        when(passwordEncoder.encode("StrongPass123")).thenReturn("$2a$10$encoded");
        when(userRepository.save(any(User.class))).thenAnswer(invocation -> invocation.getArgument(0));

        User saved = userService.registerUser(user);

        assertEquals("Ada Lovelace", saved.getFullName());
        assertEquals("ada@example.com", saved.getEmail());
        assertEquals("$2a$10$encoded", saved.getPasswordHash());
        assertEquals(Role.USER, saved.getRole());
        assertTrue(saved.getEnabled());
    }

    @Test
    void registerUser_rejectsBlankFullNameAfterTrim() {
        User user = new User();
        user.setFullName("   \t  ");
        user.setEmail("ada@example.com");
        user.setPasswordHash("StrongPass123");

        BadRequestException exception = assertThrows(
                BadRequestException.class,
                () -> userService.registerUser(user)
        );

        assertEquals("Full name is required", exception.getMessage());
        verify(userRepository, never()).save(any());
    }

    @Test
    void registerUser_rejectsPasswordExceeding72Utf8Bytes() {
        // 19 4-byte emoji characters = 38 UTF-16 chars, 76 UTF-8 bytes (> 72 byte BCrypt limit)
        String multiBytePassword = "\uD83D\uDE00".repeat(19);

        User user = new User();
        user.setFullName("Ada Lovelace");
        user.setEmail("ada@example.com");
        user.setPasswordHash(multiBytePassword);

        BadRequestException exception = assertThrows(
                BadRequestException.class,
                () -> userService.registerUser(user)
        );

        assertEquals("Password cannot exceed 72 UTF-8 bytes", exception.getMessage());
        verify(passwordEncoder, never()).encode(any());
        verify(userRepository, never()).save(any());
    }

    @Test
    void registerUser_acceptsPasswordAtExact72Utf8Bytes() {
        // 18 4-byte emoji characters = 36 UTF-16 chars, 72 UTF-8 bytes
        String exact72BytePassword = "\uD83D\uDE00".repeat(18);

        User user = new User();
        user.setFullName("Ada Lovelace");
        user.setEmail("ada@example.com");
        user.setPasswordHash(exact72BytePassword);

        when(userRepository.existsByEmail("ada@example.com")).thenReturn(false);
        when(passwordEncoder.encode(exact72BytePassword)).thenReturn("$2a$10$encoded");
        when(userRepository.save(any(User.class))).thenAnswer(invocation -> invocation.getArgument(0));

        User saved = userService.registerUser(user);

        assertEquals("$2a$10$encoded", saved.getPasswordHash());
    }

    @Test
    void registerUser_throwsDuplicateResourceOnExistingEmail() {
        User user = new User();
        user.setFullName("Ada Lovelace");
        user.setEmail("ada@example.com");
        user.setPasswordHash("StrongPass123");

        when(userRepository.existsByEmail("ada@example.com")).thenReturn(true);

        DuplicateResourceException exception = assertThrows(
                DuplicateResourceException.class,
                () -> userService.registerUser(user)
        );

        assertEquals("Email is already registered", exception.getMessage());
        verify(userRepository, never()).save(any());
    }
}
