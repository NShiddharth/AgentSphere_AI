package com.agentsphere.backend.service;

import com.agentsphere.backend.dto.request.ConversationRequest;
import com.agentsphere.backend.dto.response.ConversationResponse;
import com.agentsphere.backend.entity.Conversation;
import com.agentsphere.backend.entity.User;
import com.agentsphere.backend.exception.ResourceNotFoundException;
import com.agentsphere.backend.repository.ConversationRepository;
import com.agentsphere.backend.repository.MessageRepository;
import com.agentsphere.backend.repository.UserRepository;
import com.agentsphere.backend.service.impl.ConversationServiceImpl;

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
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ConversationServiceImplTest {

    @Mock
    private ConversationRepository conversationRepository;

    @Mock
    private MessageRepository messageRepository;

    @Mock
    private UserRepository userRepository;

    @InjectMocks
    private ConversationServiceImpl conversationService;

    @Test
    void createConversation_trimsTitleAssociatesUserReferenceAndSaves() {
        User userRef = new User();
        ReflectionTestUtils.setField(userRef, "id", 10L);

        ConversationRequest request = new ConversationRequest();
        request.setTitle("  New Research Thread  ");

        when(userRepository.getReferenceById(10L)).thenReturn(userRef);
        when(conversationRepository.save(any(Conversation.class))).thenAnswer(invocation -> {
            Conversation entity = invocation.getArgument(0);
            ReflectionTestUtils.setField(entity, "id", 101L);
            ReflectionTestUtils.setField(entity, "createdAt", LocalDateTime.now());
            ReflectionTestUtils.setField(entity, "updatedAt", LocalDateTime.now());
            return entity;
        });

        ConversationResponse response = conversationService.createConversation(10L, request);

        ArgumentCaptor<Conversation> captor = ArgumentCaptor.forClass(Conversation.class);
        verify(conversationRepository).save(captor.capture());

        assertSame(userRef, captor.getValue().getUser());
        assertEquals("New Research Thread", captor.getValue().getTitle());
        assertEquals(101L, response.id());
        assertEquals("New Research Thread", response.title());
    }

    @Test
    void getAllConversations_returnsMappedListInRepositoryOrder() {
        LocalDateTime now = LocalDateTime.now();
        Conversation newest = createConversation(2L, "Newest", now);
        Conversation older = createConversation(1L, "Older", now.minusMinutes(5));

        when(conversationRepository.findAllByUserIdOrderByUpdatedAtDesc(10L))
                .thenReturn(List.of(newest, older));

        List<ConversationResponse> responses = conversationService.getAllConversations(10L);

        assertEquals(2, responses.size());
        assertEquals(2L, responses.get(0).id());
        assertEquals("Newest", responses.get(0).title());
        assertEquals(1L, responses.get(1).id());
        assertEquals("Older", responses.get(1).title());
    }

    @Test
    void getConversation_returnsOwnedConversationAndThrows404WhenMissing() {
        Conversation owned = createConversation(5L, "Owned Chat", LocalDateTime.now());
        when(conversationRepository.findByIdAndUserId(5L, 10L)).thenReturn(Optional.of(owned));
        when(conversationRepository.findByIdAndUserId(5L, 99L)).thenReturn(Optional.empty());

        ConversationResponse response = conversationService.getConversation(5L, 10L);
        assertEquals(5L, response.id());
        assertEquals("Owned Chat", response.title());

        ResourceNotFoundException exception = assertThrows(
                ResourceNotFoundException.class,
                () -> conversationService.getConversation(5L, 99L)
        );
        assertEquals("Conversation not found", exception.getMessage());
    }

    @Test
    void updateConversation_trimsTitleWhenOwnedAndThrows404WhenUnowned() {
        Conversation owned = createConversation(5L, "Initial", LocalDateTime.now());
        when(conversationRepository.findByIdAndUserId(5L, 10L)).thenReturn(Optional.of(owned));
        when(conversationRepository.findByIdAndUserId(5L, 99L)).thenReturn(Optional.empty());
        when(conversationRepository.save(owned)).thenReturn(owned);

        ConversationRequest request = new ConversationRequest();
        request.setTitle("  Renamed Chat  ");

        ConversationResponse updated = conversationService.updateConversation(5L, 10L, request);

        assertEquals("Renamed Chat", updated.title());

        assertThrows(
                ResourceNotFoundException.class,
                () -> conversationService.updateConversation(5L, 99L, request)
        );
        verify(conversationRepository, times(1)).save(any(Conversation.class));
    }

    @Test
    void deleteConversation_deletesOwnedAndThrows404WhenUnowned() {
        Conversation owned = createConversation(5L, "To Delete", LocalDateTime.now());
        when(conversationRepository.findByIdAndUserId(5L, 10L)).thenReturn(Optional.of(owned));
        when(conversationRepository.findByIdAndUserId(5L, 99L)).thenReturn(Optional.empty());

        conversationService.deleteConversation(5L, 10L);

        assertThrows(
                ResourceNotFoundException.class,
                () -> conversationService.deleteConversation(5L, 99L)
        );
        verify(messageRepository, times(1)).deleteAllByConversationId(5L);
        verify(conversationRepository, times(1)).delete(any(Conversation.class));
    }

    private Conversation createConversation(Long id, String title, LocalDateTime updatedAt) {
        Conversation conversation = new Conversation();
        ReflectionTestUtils.setField(conversation, "id", id);
        ReflectionTestUtils.setField(conversation, "createdAt", updatedAt.minusMinutes(1));
        ReflectionTestUtils.setField(conversation, "updatedAt", updatedAt);
        conversation.setTitle(title);
        return conversation;
    }
}
