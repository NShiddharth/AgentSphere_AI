package com.agentsphere.backend.security;

import com.agentsphere.backend.entity.User;
import com.agentsphere.backend.service.UserService;

import org.springframework.http.HttpStatus;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;

@Component
public class AuthenticatedUserResolver {

    private final UserService userService;

    public AuthenticatedUserResolver(UserService userService) {
        this.userService = userService;
    }

    public UserPrincipal resolvePrincipal(Authentication authentication) {
        if (authentication == null
                || !authentication.isAuthenticated()
                || authentication instanceof AnonymousAuthenticationToken) {
            throw new ResponseStatusException(
                    HttpStatus.UNAUTHORIZED,
                    "Authentication required"
            );
        }

        Object principal = authentication.getPrincipal();

        if (principal instanceof UserPrincipal userPrincipal) {
            if (!userPrincipal.isEnabled() || userPrincipal.getId() == null) {
                throw new ResponseStatusException(
                        HttpStatus.UNAUTHORIZED,
                        "Authenticated user is not active"
                );
            }
            return userPrincipal;
        }

        if (principal instanceof UserDetails userDetails) {
            User user = userService.findByEmail(userDetails.getUsername())
                    .orElseThrow(() -> new ResponseStatusException(
                            HttpStatus.UNAUTHORIZED,
                            "Authenticated user not found"
                    ));

            if (!Boolean.TRUE.equals(user.getEnabled())) {
                throw new ResponseStatusException(
                        HttpStatus.UNAUTHORIZED,
                        "Authenticated user is not active"
                );
            }

            return UserPrincipal.from(user);
        }

        throw new ResponseStatusException(
                HttpStatus.UNAUTHORIZED,
                "Authenticated user not found"
        );
    }
}
