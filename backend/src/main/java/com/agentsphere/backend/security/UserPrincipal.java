package com.agentsphere.backend.security;

import com.agentsphere.backend.entity.User;
import com.agentsphere.backend.enums.Role;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.userdetails.UserDetails;

import java.time.LocalDateTime;
import java.util.Collection;
import java.util.List;
import java.util.Objects;

public final class UserPrincipal implements UserDetails {

    private final Long id;
    private final String fullName;
    private final String email;
    private final Role role;
    private final boolean enabled;
    private final LocalDateTime createdAt;
    private final List<GrantedAuthority> authorities;

    private UserPrincipal(
            Long id,
            String fullName,
            String email,
            Role role,
            boolean enabled,
            LocalDateTime createdAt,
            List<GrantedAuthority> authorities) {

        this.id = id;
        this.fullName = fullName;
        this.email = email;
        this.role = role;
        this.enabled = enabled;
        this.createdAt = createdAt;
        this.authorities = authorities;
    }

    public static UserPrincipal from(User user) {
        Objects.requireNonNull(user, "User must not be null");
        Role userRole = (user.getRole() != null) ? user.getRole() : Role.USER;
        boolean userEnabled = Boolean.TRUE.equals(user.getEnabled());

        return new UserPrincipal(
                user.getId(),
                user.getFullName(),
                user.getEmail(),
                userRole,
                userEnabled,
                user.getCreatedAt(),
                List.of(new SimpleGrantedAuthority("ROLE_" + userRole.name()))
        );
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public String getEmail() {
        return email;
    }

    public Role getRole() {
        return role;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }

    @Override
    public Collection<? extends GrantedAuthority> getAuthorities() {
        return authorities;
    }

    @Override
    public String getPassword() {
        // Password hash is never retained inside the security principal.
        return null;
    }

    @Override
    public String getUsername() {
        return email;
    }

    @Override
    public boolean isAccountNonExpired() {
        return true;
    }

    @Override
    public boolean isAccountNonLocked() {
        return true;
    }

    @Override
    public boolean isCredentialsNonExpired() {
        return true;
    }

    @Override
    public boolean isEnabled() {
        return enabled;
    }

    @Override
    public boolean equals(Object o) {
        if (this == o) {
            return true;
        }
        if (!(o instanceof UserPrincipal that)) {
            return false;
        }
        return Objects.equals(id, that.id) && Objects.equals(email, that.email);
    }

    @Override
    public int hashCode() {
        return Objects.hash(id, email);
    }

    @Override
    public String toString() {
        return "UserPrincipal{" +
                "id=" + id +
                ", email='" + email + '\'' +
                ", role=" + role +
                ", enabled=" + enabled +
                '}';
    }
}
