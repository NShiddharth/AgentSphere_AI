package com.agentsphere.backend.service;

import com.agentsphere.backend.dto.request.MessageRequest;
import com.agentsphere.backend.dto.response.MessageResponse;
import com.agentsphere.backend.entity.Conversation;
import com.agentsphere.backend.entity.Message;
import com.agentsphere.backend.enums.MessageRole;
import com.agentsphere.backend.exception.BadRequestException;
import com.agentsphere.backend.exception.ResourceNotFoundException;
import com.agentsphere.backend.repository.ConversationRepository;
import com.agentsphere.backend.repository.MessageRepository;
import com.agentsphere.backend.service.impl.MessageServiceImpl;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.test.util.ReflectionTestUtils;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class MessageServiceImplTest {

    @Mock
    private MessageRepository messageRepository;

    @Mock
    private ConversationRepository conversationRepository;

    @InjectMocks
    private MessageServiceImpl messageService;

    @Test
    void createMessage_assignsUserRoleTrimsContentAndTouchesConversation() {
        LocalDateTime initialUpdatedAt = LocalDateTime.now().minusMinutes(10);
        Conversation conversation = createConversation(12L, "RAG Design", initialUpdatedAt);

        MessageRequest request = new MessageRequest();
        request.setContent("  Explain multi-agent retrieval flow.  ");

        when(conversationRepository.findByIdAndUserId(12L, 5L)).thenReturn(Optional.of(conversation));
        when(messageRepository.save(any(Message.class))).thenAnswer(invocation -> {
            Message msg = invocation.getArgument(0);
            ReflectionTestUtils.setField(msg, "id", 201L);
            ReflectionTestUtils.setField(msg, "createdAt", LocalDateTime.now());
            ReflectionTestUtils.setField(msg, "updatedAt", LocalDateTime.now());
            return msg;
        });

        MessageResponse response = messageService.createMessage(12L, 5L, request);

        ArgumentCaptor<Message> captor = ArgumentCaptor.forClass(Message.class);
        verify(messageRepository).save(captor.capture());
        verify(conversationRepository).save(conversation);

        assertSame(conversation, captor.getValue().getConversation());
        assertEquals(MessageRole.USER, captor.getValue().getSenderRole());
        assertEquals("Explain multi-agent retrieval flow.", captor.getValue().getContent());
        assertTrue(conversation.getUpdatedAt().isAfter(initialUpdatedAt));

        assertEquals(201L, response.id());
        assertEquals(12L, response.conversationId());
        assertEquals("USER", response.senderRole());
        assertEquals("Explain multi-agent retrieval flow.", response.content());
    }

    @Test
    void createAssistantMessage_assignsAssistantRoleTrimsContentAndEnforcesOwnership() {
        LocalDateTime initialUpdatedAt = LocalDateTime.now().minusMinutes(10);
        Conversation conversation = createConversation(12L, "RAG Design", initialUpdatedAt);

        when(conversationRepository.findByIdAndUserId(12L, 5L)).thenReturn(Optional.of(conversation));
        when(conversationRepository.findByIdAndUserId(12L, 99L)).thenReturn(Optional.empty());
        when(messageRepository.save(any(Message.class))).thenAnswer(invocation -> {
            Message msg = invocation.getArgument(0);
            ReflectionTestUtils.setField(msg, "id", 202L);
            ReflectionTestUtils.setField(msg, "createdAt", LocalDateTime.now());
            ReflectionTestUtils.setField(msg, "updatedAt", LocalDateTime.now());
            return msg;
        });

        MessageResponse response = messageService.createAssistantMessage(
                12L,
                5L,
                "  Verification complete.  "
        );

        ArgumentCaptor<Message> captor = ArgumentCaptor.forClass(Message.class);
        verify(messageRepository).save(captor.capture());
        verify(conversationRepository).save(conversation);

        assertEquals(MessageRole.ASSISTANT, captor.getValue().getSenderRole());
        assertEquals("Verification complete.", captor.getValue().getContent());
        assertEquals("ASSISTANT", response.senderRole());
        assertEquals("Verification complete.", response.content());
        assertTrue(conversation.getUpdatedAt().isAfter(initialUpdatedAt));

        assertThrows(
                ResourceNotFoundException.class,
                () -> messageService.createAssistantMessage(12L, 99L, "Denied")
        );
    }

    @Test
    void createMessage_rejectsBlankAndOversizedContent() {
        MessageRequest blankRequest = new MessageRequest();
        blankRequest.setContent("   \n\t  ");

        assertThrows(
                BadRequestException.class,
                () -> messageService.createMessage(12L, 5L, blankRequest)
        );

        MessageRequest oversizedRequest = new MessageRequest();
        oversizedRequest.setContent("A".repeat(MessageRequest.MAX_CONTENT_LENGTH + 1));

        assertThrows(
                BadRequestException.class,
                () -> messageService.createMessage(12L, 5L, oversizedRequest)
        );

        verify(messageRepository, never()).save(any());
    }

    @Test
    void createMessage_throws404WhenConversationNotOwnedOrMissing() {
        MessageRequest request = new MessageRequest();
        request.setContent("Hello");

        when(conversationRepository.findByIdAndUserId(12L, 99L)).thenReturn(Optional.empty());

        ResourceNotFoundException exception = assertThrows(
                ResourceNotFoundException.class,
                () -> messageService.createMessage(12L, 99L, request)
        );

        assertEquals("Conversation not found", exception.getMessage());
        verify(messageRepository, never()).save(any());
    }

    @Test
    void getMessagesByConversation_returnsChronologicalMessagesAndEnforcesOwnership() {
        Conversation conversation = createConversation(12L, "RAG Design", LocalDateTime.now());
        LocalDateTime now = LocalDateTime.now();

        Message first = createMessage(1L, conversation, MessageRole.USER, "Hi", now.minusSeconds(10));
        Message second = createMessage(2L, conversation, MessageRole.ASSISTANT, "Hello!", now);

        when(conversationRepository.existsByIdAndUserId(12L, 5L)).thenReturn(true);
        when(conversationRepository.existsByIdAndUserId(12L, 99L)).thenReturn(false);
        when(messageRepository.findAllByConversationIdOrderByCreatedAtAscIdAsc(12L))
                .thenReturn(List.of(first, second));

        List<MessageResponse> messages = messageService.getMessagesByConversation(12L, 5L);

        assertEquals(2, messages.size());
        assertEquals("USER", messages.get(0).senderRole());
        assertEquals("Hi", messages.get(0).content());
        assertEquals("ASSISTANT", messages.get(1).senderRole());
        assertEquals("Hello!", messages.get(1).content());

        assertThrows(
                ResourceNotFoundException.class,
                () -> messageService.getMessagesByConversation(12L, 99L)
        );
    }

    private Conversation createConversation(Long id, String title, LocalDateTime updatedAt) {
        Conversation conversation = new Conversation();
        ReflectionTestUtils.setField(conversation, "id", id);
        ReflectionTestUtils.setField(conversation, "createdAt", updatedAt.minusMinutes(1));
        ReflectionTestUtils.setField(conversation, "updatedAt", updatedAt);
        conversation.setTitle(title);
        return conversation;
    }

    private Message createMessage(
            Long id,
            Conversation conversation,
            MessageRole role,
            String content,
            LocalDateTime createdAt) {

        Message message = new Message();
        ReflectionTestUtils.setField(message, "id", id);
        ReflectionTestUtils.setField(message, "createdAt", createdAt);
        ReflectionTestUtils.setField(message, "updatedAt", createdAt);
        message.setConversation(conversation);
        message.setSenderRole(role);
        message.setContent(content);
        return message;
    }
}
