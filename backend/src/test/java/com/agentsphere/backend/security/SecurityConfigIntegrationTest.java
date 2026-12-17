package com.agentsphere.backend.security;

import com.agentsphere.backend.entity.User;
import com.agentsphere.backend.enums.Role;
import com.agentsphere.backend.repository.ConversationRepository;
import com.agentsphere.backend.repository.UserRepository;
import com.jayway.jsonpath.JsonPath;

import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.io.Decoders;
import io.jsonwebtoken.security.Keys;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import javax.crypto.SecretKey;
import java.util.Date;

import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.is;
import static org.hamcrest.Matchers.notNullValue;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class SecurityConfigIntegrationTest {

    private static final String DIFFERENT_BASE64_SECRET =
            "b3RoZXItdGVzdC1vbmx5LWp3dC1zZWNyZXQta2V5LXdpdGgtMzgtYnl0ZXM=";

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private UserRepository userRepository;

    @Autowired
    private ConversationRepository conversationRepository;

    @Autowired
    private RestAccessDeniedHandler restAccessDeniedHandler;

    @Value("${app.jwt.secret}")
    private String jwtSecret;

    @BeforeEach
    void setUp() {
        conversationRepository.deleteAll();
        userRepository.deleteAll();
    }

    @Test
    void publicHealthEndpoint_remainsAccessibleWithoutToken() throws Exception {
        mockMvc.perform(get("/api/v1/health"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("UP"));
    }

    @Test
    void protectedEndpoints_withoutToken_returnStandardized401Json() throws Exception {
        mockMvc.perform(get("/api/v1/conversations"))
                .andExpect(status().isUnauthorized())
                .andExpect(header().string("Content-Type", containsString(MediaType.APPLICATION_JSON_VALUE)))
                .andExpect(jsonPath("$.timestamp", is(notNullValue())))
                .andExpect(jsonPath("$.status").value(401))
                .andExpect(jsonPath("$.error").value("Authentication required"))
                .andExpect(jsonPath("$.path").value("/api/v1/conversations"));
    }

    @Test
    void protectedEndpoint_withMalformedAndEmptyBearerTokens_returnStandardized401Json() throws Exception {
        mockMvc.perform(get("/api/v1/auth/me")
                        .header("Authorization", "Bearer invalid.malformed.token"))
                .andExpect(status().isUnauthorized())
                .andExpect(header().string("Content-Type", containsString(MediaType.APPLICATION_JSON_VALUE)))
                .andExpect(jsonPath("$.timestamp", is(notNullValue())))
                .andExpect(jsonPath("$.status").value(401))
                .andExpect(jsonPath("$.error").value("Invalid JWT token"))
                .andExpect(jsonPath("$.path").value("/api/v1/auth/me"));

        mockMvc.perform(get("/api/v1/auth/me")
                        .header("Authorization", "Bearer   "))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.status").value(401))
                .andExpect(jsonPath("$.error").value("Invalid JWT token"))
                .andExpect(jsonPath("$.path").value("/api/v1/auth/me"));
    }

    @Test
    void protectedEndpoint_withTamperedToken_returnsStandardized401Json() throws Exception {
        String validToken = registerAndLogin("ada@example.com", "Password123!");
        int signatureStart = validToken.lastIndexOf('.') + 1;
        char originalChar = validToken.charAt(signatureStart);
        char alteredChar = ('A' == originalChar) ? 'B' : 'A';
        String tamperedToken = validToken.substring(0, signatureStart)
                + alteredChar
                + validToken.substring(signatureStart + 1);

        mockMvc.perform(get("/api/v1/conversations")
                        .header("Authorization", "Bearer " + tamperedToken))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.timestamp", is(notNullValue())))
                .andExpect(jsonPath("$.status").value(401))
                .andExpect(jsonPath("$.error").value("Invalid JWT token"))
                .andExpect(jsonPath("$.path").value("/api/v1/conversations"));

        SecretKey foreignKey = Keys.hmacShaKeyFor(Decoders.BASE64.decode(DIFFERENT_BASE64_SECRET));
        String wrongKeyToken = Jwts.builder()
                .subject("ada@example.com")
                .issuedAt(new Date())
                .expiration(new Date(System.currentTimeMillis() + 60_000L))
                .signWith(foreignKey)
                .compact();

        mockMvc.perform(get("/api/v1/conversations")
                        .header("Authorization", "Bearer " + wrongKeyToken))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.status").value(401))
                .andExpect(jsonPath("$.error").value("Invalid JWT token"));
    }

    @Test
    void protectedEndpoint_withExpiredToken_returnsStandardized401Json() throws Exception {
        registerAndLogin("ada@example.com", "Password123!");

        SecretKey signingKey = Keys.hmacShaKeyFor(Decoders.BASE64.decode(jwtSecret));
        String expiredToken = Jwts.builder()
                .subject("ada@example.com")
                .claim("role", Role.USER.name())
                .issuedAt(new Date(System.currentTimeMillis() - 120_000L))
                .expiration(new Date(System.currentTimeMillis() - 60_000L))
                .signWith(signingKey)
                .compact();

        mockMvc.perform(get("/api/v1/conversations")
                        .header("Authorization", "Bearer " + expiredToken))
                .andExpect(status().isUnauthorized())
                .andExpect(header().string("Content-Type", containsString(MediaType.APPLICATION_JSON_VALUE)))
                .andExpect(jsonPath("$.timestamp", is(notNullValue())))
                .andExpect(jsonPath("$.status").value(401))
                .andExpect(jsonPath("$.error").value("JWT token has expired"))
                .andExpect(jsonPath("$.path").value("/api/v1/conversations"));
    }

    @Test
    void protectedEndpoint_withDisabledUserToken_returns401Json() throws Exception {
        String token = registerAndLogin("ada@example.com", "Password123!");

        User user = userRepository.findByEmail("ada@example.com").orElseThrow();
        user.setEnabled(false);
        userRepository.save(user);

        mockMvc.perform(get("/api/v1/conversations")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.status").value(401))
                .andExpect(jsonPath("$.error").value("Invalid or inactive authentication token"))
                .andExpect(jsonPath("$.path").value("/api/v1/conversations"));
    }

    @Test
    void publicAuthEndpoint_withExpiredToken_stillRemainsPermitted() throws Exception {
        SecretKey signingKey = Keys.hmacShaKeyFor(Decoders.BASE64.decode(jwtSecret));
        String expiredToken = Jwts.builder()
                .subject("ada@example.com")
                .issuedAt(new Date(System.currentTimeMillis() - 120_000L))
                .expiration(new Date(System.currentTimeMillis() - 60_000L))
                .signWith(signingKey)
                .compact();

        mockMvc.perform(get("/api/v1/health")
                        .header("Authorization", "Bearer " + expiredToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("UP"));
    }

    @Test
    void corsPreflight_allowsConfiguredOriginAndRejectsDisallowedOrigin() throws Exception {
        mockMvc.perform(options("/api/v1/conversations")
                        .header("Origin", "http://localhost:5173")
                        .header("Access-Control-Request-Method", "POST")
                        .header("Access-Control-Request-Headers", "Authorization, Content-Type"))
                .andExpect(status().isOk())
                .andExpect(header().string("Access-Control-Allow-Origin", "http://localhost:5173"))
                .andExpect(header().string("Access-Control-Allow-Credentials", "true"))
                .andExpect(header().string("Access-Control-Allow-Headers", containsString("Authorization")));

        mockMvc.perform(options("/api/v1/conversations")
                        .header("Origin", "https://untrusted.example.com")
                        .header("Access-Control-Request-Method", "POST"))
                .andExpect(status().isForbidden())
                .andExpect(header().doesNotExist("Access-Control-Allow-Origin"));
    }

    @Test
    void accessDeniedHandler_writesStandardized403Json() throws Exception {
        MockHttpServletRequest request = new MockHttpServletRequest("GET", "/api/v1/admin/audit");
        MockHttpServletResponse response = new MockHttpServletResponse();

        restAccessDeniedHandler.handle(request, response, new AccessDeniedException("Forbidden"));

        assertEquals(403, response.getStatus());
        assertEquals("application/json;charset=UTF-8", response.getContentType());

        String body = response.getContentAsString();
        assertNotNull(JsonPath.read(body, "$.timestamp"));
        assertEquals(403, ((Number) JsonPath.read(body, "$.status")).intValue());
        assertEquals("Access denied", JsonPath.read(body, "$.error"));
        assertEquals("/api/v1/admin/audit", JsonPath.read(body, "$.path"));
    }

    private String registerAndLogin(String email, String password) throws Exception {
        mockMvc.perform(post("/api/v1/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "fullName": "Ada Lovelace",
                                  "email": "%s",
                                  "password": "%s"
                                }
                                """.formatted(email, password)))
                .andExpect(status().isCreated());

        MvcResult loginResult = mockMvc.perform(post("/api/v1/auth/login")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "email": "%s",
                                  "password": "%s"
                                }
                                """.formatted(email, password)))
                .andExpect(status().isOk())
                .andReturn();

        return JsonPath.read(loginResult.getResponse().getContentAsString(), "$.accessToken");
    }
}
