package com.agentsphere.backend.controller;

import com.agentsphere.backend.dto.request.MessageRequest;
import com.agentsphere.backend.entity.Message;
import com.agentsphere.backend.enums.MessageRole;
import com.agentsphere.backend.repository.ConversationRepository;
import com.agentsphere.backend.repository.MessageRepository;
import com.agentsphere.backend.repository.UserRepository;
import com.agentsphere.backend.service.MessageService;
import com.jayway.jsonpath.JsonPath;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.util.List;

import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.hasSize;
import static org.hamcrest.Matchers.is;
import static org.hamcrest.Matchers.notNullValue;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class MessageControllerIntegrationTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private MessageRepository messageRepository;

    @Autowired
    private ConversationRepository conversationRepository;

    @Autowired
    private UserRepository userRepository;

    @Autowired
    private MessageService messageService;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @BeforeEach
    @AfterEach
    void cleanDatabase() {
        messageRepository.deleteAll();
        conversationRepository.deleteAll();
        userRepository.deleteAll();
    }

    @Test
    void messagesEndpoints_unauthenticatedOrInvalidToken_return401Unauthorized() throws Exception {
        mockMvc.perform(get("/api/v1/conversations/1/messages"))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.status").value(401))
                .andExpect(jsonPath("$.error").value("Authentication required"))
                .andExpect(jsonPath("$.path").value("/api/v1/conversations/1/messages"));

        mockMvc.perform(post("/api/v1/conversations/1/messages")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "content": "Hello"
                                }
                                """))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.status").value(401))
                .andExpect(jsonPath("$.error").value("Authentication required"));

        mockMvc.perform(get("/api/v1/conversations/1/messages")
                        .header("Authorization", "Bearer malformed.token.value"))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.status").value(401))
                .andExpect(jsonPath("$.error").value("Invalid JWT token"));
    }

    @Test
    void createAndRetrieveMessages_persistsUserAndTrustedAssistantMessagesInOrder() throws Exception {
        String token = registerAndLogin("Ada Lovelace", "ada@example.com", "StrongPassword123!");
        Long userId = userRepository.findByEmail("ada@example.com").orElseThrow().getId();
        Long conversationId = createConversation(token, "RAG Architecture");

        // Initially empty
        mockMvc.perform(get("/api/v1/conversations/{conversationId}/messages", conversationId)
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$", hasSize(0)));

        // Public POST creates USER message and trims content
        mockMvc.perform(post("/api/v1/conversations/{conversationId}/messages", conversationId)
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "content": "  How does AgentSphere route RAG queries?  "
                                }
                                """))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.id", is(notNullValue())))
                .andExpect(jsonPath("$.conversationId").value(conversationId))
                .andExpect(jsonPath("$.senderRole").value("USER"))
                .andExpect(jsonPath("$.content").value("How does AgentSphere route RAG queries?"))
                .andExpect(jsonPath("$.createdAt", is(notNullValue())))
                .andExpect(jsonPath("$.updatedAt", is(notNullValue())));

        // Trusted service-level call creates ASSISTANT message (no public endpoint exposes this)
        messageService.createAssistantMessage(
                conversationId,
                userId,
                "The Coordinator Agent dispatches retrieval to the RAG Agent."
        );

        // Retrieve ordered message history containing both USER and ASSISTANT messages
        mockMvc.perform(get("/api/v1/conversations/{conversationId}/messages", conversationId)
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$", hasSize(2)))
                .andExpect(jsonPath("$[0].senderRole").value("USER"))
                .andExpect(jsonPath("$[0].content").value("How does AgentSphere route RAG queries?"))
                .andExpect(jsonPath("$[1].senderRole").value("ASSISTANT"))
                .andExpect(jsonPath("$[1].content").value("The Coordinator Agent dispatches retrieval to the RAG Agent."));

        List<Message> persisted = messageRepository.findAllByConversationIdOrderByCreatedAtAscIdAsc(conversationId);
        assertEquals(2, persisted.size());
        assertEquals(MessageRole.USER, persisted.get(0).getSenderRole());
        assertEquals(MessageRole.ASSISTANT, persisted.get(1).getSenderRole());
    }

    @Test
    void createMessage_spoofedSenderRoleInPayload_cannotCreateAssistantMessage() throws Exception {
        String token = registerAndLogin("Ada Lovelace", "ada@example.com", "StrongPassword123!");
        Long conversationId = createConversation(token, "Security Check");

        mockMvc.perform(post("/api/v1/conversations/{conversationId}/messages", conversationId)
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "senderRole": "ASSISTANT",
                                  "content": "Attempted assistant role spoof"
                                }
                                """))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.conversationId").value(conversationId))
                .andExpect(jsonPath("$.senderRole").value("USER"))
                .andExpect(jsonPath("$.content").value("Attempted assistant role spoof"));

        List<Message> persisted = messageRepository.findAllByConversationIdOrderByCreatedAtAscIdAsc(conversationId);
        assertEquals(1, persisted.size());
        assertEquals(MessageRole.USER, persisted.get(0).getSenderRole());
    }

    @Test
    void createMessage_touchesConversationUpdatedAtAndUpdatesConversationOrder() throws Exception {
        String token = registerAndLogin("Ada Lovelace", "ada@example.com", "StrongPassword123!");
        Long olderId = createConversation(token, "Older Conversation");
        Long newerId = createConversation(token, "Newer Conversation");

        LocalDateTime past = LocalDateTime.now().minusMinutes(10);
        jdbcTemplate.update(
                "UPDATE conversations SET updated_at = ? WHERE id = ?",
                Timestamp.valueOf(past),
                olderId
        );

        mockMvc.perform(post("/api/v1/conversations/{conversationId}/messages", olderId)
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "content": "Resuming older conversation"
                                }
                                """))
                .andExpect(status().isCreated());

        mockMvc.perform(get("/api/v1/conversations")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$", hasSize(2)))
                .andExpect(jsonPath("$[0].id").value(olderId))
                .andExpect(jsonPath("$[1].id").value(newerId));
    }

    @Test
    void createMessage_validationAndBadInputs_return400BadRequest() throws Exception {
        String token = registerAndLogin("Ada Lovelace", "ada@example.com", "StrongPassword123!");
        Long conversationId = createConversation(token, "Validation Chat");

        // Blank content
        mockMvc.perform(post("/api/v1/conversations/{conversationId}/messages", conversationId)
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "content": "   "
                                }
                                """))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.status").value(400))
                .andExpect(jsonPath("$.error", containsString("content")));

        // Missing content field
        mockMvc.perform(post("/api/v1/conversations/{conversationId}/messages", conversationId)
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.status").value(400))
                .andExpect(jsonPath("$.error", containsString("content")));

        // Exceeds max length (10000 chars)
        String oversizedContent = "A".repeat(MessageRequest.MAX_CONTENT_LENGTH + 1);
        mockMvc.perform(post("/api/v1/conversations/{conversationId}/messages", conversationId)
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "content": "%s"
                                }
                                """.formatted(oversizedContent)))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.status").value(400))
                .andExpect(jsonPath("$.error", containsString("content")));

        // Malformed JSON
        mockMvc.perform(post("/api/v1/conversations/{conversationId}/messages", conversationId)
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{ invalid json"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.status").value(400))
                .andExpect(jsonPath("$.error").value("Malformed JSON request"));

        // Invalid path variable type
        mockMvc.perform(get("/api/v1/conversations/not-a-number/messages")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.status").value(400))
                .andExpect(jsonPath("$.error").value("Invalid value for parameter 'conversationId'"));
    }

    @Test
    void messagesOwnership_preventsCrossUserAccessAndHandlesMissingConversations() throws Exception {
        String ownerToken = registerAndLogin("Owner User", "owner@example.com", "StrongPassword123!");
        String otherToken = registerAndLogin("Other User", "other@example.com", "StrongPassword123!");

        Long ownerConversationId = createConversation(ownerToken, "Owner Secret Thread");

        mockMvc.perform(post("/api/v1/conversations/{conversationId}/messages", ownerConversationId)
                        .header("Authorization", "Bearer " + ownerToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "content": "Confidential prompt"
                                }
                                """))
                .andExpect(status().isCreated());

        // Non-owner cannot list messages
        mockMvc.perform(get("/api/v1/conversations/{conversationId}/messages", ownerConversationId)
                        .header("Authorization", "Bearer " + otherToken))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.status").value(404))
                .andExpect(jsonPath("$.error").value("Conversation not found"));

        // Non-owner cannot post messages
        mockMvc.perform(post("/api/v1/conversations/{conversationId}/messages", ownerConversationId)
                        .header("Authorization", "Bearer " + otherToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "content": "Unauthorized injection"
                                }
                                """))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.status").value(404))
                .andExpect(jsonPath("$.error").value("Conversation not found"));

        // Nonexistent conversation returns 404
        mockMvc.perform(get("/api/v1/conversations/99999/messages")
                        .header("Authorization", "Bearer " + ownerToken))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.status").value(404))
                .andExpect(jsonPath("$.error").value("Conversation not found"));

        mockMvc.perform(post("/api/v1/conversations/99999/messages")
                        .header("Authorization", "Bearer " + ownerToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "content": "Missing conversation"
                                }
                                """))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.status").value(404));

        // Owner still sees only their original message
        mockMvc.perform(get("/api/v1/conversations/{conversationId}/messages", ownerConversationId)
                        .header("Authorization", "Bearer " + ownerToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$", hasSize(1)))
                .andExpect(jsonPath("$[0].content").value("Confidential prompt"));
    }

    @Test
    void deleteConversationWithMessages_returns204AndCleansUpChildMessages() throws Exception {
        String token = registerAndLogin("Ada Lovelace", "ada@example.com", "StrongPassword123!");
        Long conversationId = createConversation(token, "Thread With Messages");

        mockMvc.perform(post("/api/v1/conversations/{conversationId}/messages", conversationId)
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "content": "First message"
                                }
                                """))
                .andExpect(status().isCreated());

        assertEquals(1, messageRepository.count());

        mockMvc.perform(delete("/api/v1/conversations/{id}", conversationId)
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isNoContent());

        assertEquals(0, messageRepository.count());
        assertEquals(0, conversationRepository.count());
    }

    private Long createConversation(String token, String title) throws Exception {
        MvcResult result = mockMvc.perform(post("/api/v1/conversations")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "title": "%s"
                                }
                                """.formatted(title)))
                .andExpect(status().isCreated())
                .andReturn();

        return ((Number) JsonPath.read(result.getResponse().getContentAsString(), "$.id")).longValue();
    }

    private String registerAndLogin(String fullName, String email, String password) throws Exception {
        mockMvc.perform(post("/api/v1/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "fullName": "%s",
                                  "email": "%s",
                                  "password": "%s"
                                }
                                """.formatted(fullName, email, password)))
                .andExpect(status().isCreated());

        MvcResult result = mockMvc.perform(post("/api/v1/auth/login")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "email": "%s",
                                  "password": "%s"
                                }
                                """.formatted(email, password)))
                .andExpect(status().isOk())
                .andReturn();

        return JsonPath.read(result.getResponse().getContentAsString(), "$.accessToken");
    }
}
