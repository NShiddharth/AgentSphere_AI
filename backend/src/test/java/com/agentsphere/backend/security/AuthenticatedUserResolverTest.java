package com.agentsphere.backend.security;

import com.agentsphere.backend.entity.User;
import com.agentsphere.backend.enums.Role;
import com.agentsphere.backend.service.UserService;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.HttpStatus;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.web.server.ResponseStatusException;

import java.time.LocalDateTime;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class AuthenticatedUserResolverTest {

    @Mock
    private UserService userService;

    @InjectMocks
    private AuthenticatedUserResolver resolver;

    @Test
    void userPrincipal_carriesSafeUserDetailsWithoutPasswordHash() {
        User user = createUser(42L, "Ada Lovelace", "ada@example.com", true);

        UserPrincipal principal = UserPrincipal.from(user);

        assertEquals(42L, principal.getId());
        assertEquals("Ada Lovelace", principal.getFullName());
        assertEquals("ada@example.com", principal.getEmail());
        assertEquals("ada@example.com", principal.getUsername());
        assertEquals(Role.USER, principal.getRole());
        assertTrue(principal.isEnabled());
        assertNull(principal.getPassword());
        assertTrue(principal.getAuthorities().stream()
                .anyMatch(auth -> "ROLE_USER".equals(auth.getAuthority())));
        assertFalse(principal.toString().contains("secret-bcrypt-hash"));
    }

    @Test
    void resolvePrincipal_returnsUserPrincipalDirectlyWithoutDatabaseLookup() {
        User user = createUser(7L, "Grace Hopper", "grace@example.com", true);
        UserPrincipal principal = UserPrincipal.from(user);

        UsernamePasswordAuthenticationToken authentication =
                new UsernamePasswordAuthenticationToken(
                        principal,
                        null,
                        principal.getAuthorities()
                );

        UserPrincipal resolved = resolver.resolvePrincipal(authentication);

        assertSame(principal, resolved);
        verifyNoInteractions(userService);
    }

    @Test
    void resolvePrincipal_fallsBackForGenericUserDetailsAndThrows401WhenMissing() {
        UserDetails genericUser = org.springframework.security.core.userdetails.User
                .withUsername("missing@example.com")
                .password("ignored")
                .authorities("ROLE_USER")
                .build();

        UsernamePasswordAuthenticationToken authentication =
                new UsernamePasswordAuthenticationToken(
                        genericUser,
                        null,
                        genericUser.getAuthorities()
                );

        when(userService.findByEmail("missing@example.com")).thenReturn(Optional.empty());

        ResponseStatusException exception = assertThrows(
                ResponseStatusException.class,
                () -> resolver.resolvePrincipal(authentication)
        );

        assertEquals(HttpStatus.UNAUTHORIZED, exception.getStatusCode());
        assertEquals("Authenticated user not found", exception.getReason());
        verify(userService).findByEmail("missing@example.com");
    }

    @Test
    void resolvePrincipal_rejectsNullAnonymousAndDisabledPrincipalWith401() {
        ResponseStatusException nullEx = assertThrows(
                ResponseStatusException.class,
                () -> resolver.resolvePrincipal(null)
        );
        assertEquals(HttpStatus.UNAUTHORIZED, nullEx.getStatusCode());

        AnonymousAuthenticationToken anonymous = new AnonymousAuthenticationToken(
                "key",
                "anonymousUser",
                AuthorityUtils.createAuthorityList("ROLE_ANONYMOUS")
        );
        ResponseStatusException anonEx = assertThrows(
                ResponseStatusException.class,
                () -> resolver.resolvePrincipal(anonymous)
        );
        assertEquals(HttpStatus.UNAUTHORIZED, anonEx.getStatusCode());

        User disabledUser = createUser(9L, "Disabled User", "disabled@example.com", false);
        UserPrincipal disabledPrincipal = UserPrincipal.from(disabledUser);
        UsernamePasswordAuthenticationToken disabledAuth =
                new UsernamePasswordAuthenticationToken(
                        disabledPrincipal,
                        null,
                        disabledPrincipal.getAuthorities()
                );
        ResponseStatusException disabledEx = assertThrows(
                ResponseStatusException.class,
                () -> resolver.resolvePrincipal(disabledAuth)
        );
        assertEquals(HttpStatus.UNAUTHORIZED, disabledEx.getStatusCode());
    }

    private User createUser(Long id, String fullName, String email, boolean enabled) {
        User user = new User();
        ReflectionTestUtils.setField(user, "id", id);
        ReflectionTestUtils.setField(user, "createdAt", LocalDateTime.now());
        user.setFullName(fullName);
        user.setEmail(email);
        user.setPasswordHash("secret-bcrypt-hash");
        user.setRole(Role.USER);
        user.setEnabled(enabled);
        return user;
    }
}
