package com.agentsphere.backend.security;

import com.agentsphere.backend.entity.User;
import com.agentsphere.backend.enums.Role;

import io.jsonwebtoken.ExpiredJwtException;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.MalformedJwtException;
import io.jsonwebtoken.io.Decoders;
import io.jsonwebtoken.security.Keys;
import io.jsonwebtoken.security.SignatureException;

import org.junit.jupiter.api.Test;

import javax.crypto.SecretKey;
import java.util.Date;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class JwtServiceTest {

    private static final String TEST_SECRET =
            "YWdlbnRzcGhlcmUtYWktdGVzdC1wcm9maWxlLXNpZ25pbmcta2V5LTM4NGJpdA==";
    private static final String OTHER_SECRET =
            "b3RoZXItdGVzdC1vbmx5LWp3dC1zZWNyZXQta2V5LXdpdGgtMzgtYnl0ZXM=";

    @Test
    void generateAndValidateToken_succeedsForActiveMatchingUser() {
        JwtService jwtService = new JwtService(TEST_SECRET, 60_000L);
        User user = createUser("ada@example.com", true);

        String token = jwtService.generateToken(user);

        assertEquals("ada@example.com", jwtService.extractUsername(token));
        assertTrue(jwtService.isTokenValid(token, user));
        assertFalse(jwtService.isTokenValid(token, createUser("other@example.com", true)));
        assertFalse(jwtService.isTokenValid(token, createUser("ada@example.com", false)));
    }

    @Test
    void expiredToken_throwsExpiredJwtExceptionAndFailsValidation() {
        JwtService expiredGenerator = new JwtService(TEST_SECRET, -10_000L);
        JwtService jwtService = new JwtService(TEST_SECRET, 60_000L);
        User user = createUser("ada@example.com", true);

        String expiredToken = expiredGenerator.generateToken(user);

        assertThrows(ExpiredJwtException.class, () -> jwtService.extractUsername(expiredToken));
        assertFalse(jwtService.isTokenValid(expiredToken, user));
    }

    @Test
    void malformedToken_throwsMalformedJwtExceptionAndFailsValidation() {
        JwtService jwtService = new JwtService(TEST_SECRET, 60_000L);
        User user = createUser("ada@example.com", true);

        assertThrows(MalformedJwtException.class, () -> jwtService.extractUsername("not-a-jwt-token"));
        assertFalse(jwtService.isTokenValid("not-a-jwt-token", user));
    }

    @Test
    void tamperedSignatureToken_throwsSignatureExceptionAndFailsValidation() {
        JwtService jwtService = new JwtService(TEST_SECRET, 60_000L);
        JwtService differentKeyService = new JwtService(OTHER_SECRET, 60_000L);
        User user = createUser("ada@example.com", true);

        String wrongKeyToken = differentKeyService.generateToken(user);

        assertThrows(SignatureException.class, () -> jwtService.extractUsername(wrongKeyToken));
        assertFalse(jwtService.isTokenValid(wrongKeyToken, user));
    }

    @Test
    void tokenMissingExpiration_failsValidationSafely() {
        JwtService jwtService = new JwtService(TEST_SECRET, 60_000L);
        SecretKey key = Keys.hmacShaKeyFor(Decoders.BASE64.decode(TEST_SECRET));
        User user = createUser("ada@example.com", true);

        String tokenWithoutExpiration = Jwts.builder()
                .subject("ada@example.com")
                .issuedAt(new Date())
                .signWith(key)
                .compact();

        assertFalse(jwtService.isTokenValid(tokenWithoutExpiration, user));
    }

    private User createUser(String email, boolean enabled) {
        User user = new User();
        user.setFullName("Ada Lovelace");
        user.setEmail(email);
        user.setPasswordHash("hashed");
        user.setRole(Role.USER);
        user.setEnabled(enabled);
        return user;
    }
}
