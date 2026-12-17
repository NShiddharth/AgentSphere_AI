
package com.agentsphere.backend.controller;

import com.agentsphere.backend.dto.request.LoginRequest;
import com.agentsphere.backend.dto.request.RegisterRequest;
import com.agentsphere.backend.dto.response.LoginResponse;
import com.agentsphere.backend.dto.response.UserResponse;
import com.agentsphere.backend.entity.User;
import com.agentsphere.backend.security.AuthenticatedUserResolver;
import com.agentsphere.backend.security.UserPrincipal;
import com.agentsphere.backend.service.AuthService;
import com.agentsphere.backend.service.UserService;

import jakarta.validation.Valid;

import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/v1/auth")
public class AuthController {

    private final UserService userService;
    private final AuthService authService;
    private final AuthenticatedUserResolver authenticatedUserResolver;

    public AuthController(
            UserService userService,
            AuthService authService,
            AuthenticatedUserResolver authenticatedUserResolver) {

        this.userService = userService;
        this.authService = authService;
        this.authenticatedUserResolver = authenticatedUserResolver;
    }

    // User registration
    @PostMapping("/register")
    @ResponseStatus(HttpStatus.CREATED)
    public UserResponse register(
            @Valid @RequestBody RegisterRequest request) {

        User user = new User();
        user.setFullName(request.getFullName().trim());
        user.setEmail(request.getEmail().trim().toLowerCase());
        user.setPasswordHash(request.getPassword());

        User registeredUser = userService.registerUser(user);

        return UserResponse.from(registeredUser);
    }

    // User login
    @PostMapping("/login")
    public LoginResponse login(
            @Valid @RequestBody LoginRequest request) {

        return authService.login(request);
    }

    // Get currently authenticated user
    @GetMapping("/me")
    public UserResponse getCurrentUser(
            Authentication authentication) {

        UserPrincipal principal =
                authenticatedUserResolver.resolvePrincipal(authentication);

        return UserResponse.from(principal);
    }
}
