
package com.agentsphere.backend.security;

import com.agentsphere.backend.entity.User;
import com.agentsphere.backend.repository.UserRepository;

import io.jsonwebtoken.ExpiredJwtException;
import io.jsonwebtoken.JwtException;
import io.jsonwebtoken.MalformedJwtException;
import io.jsonwebtoken.UnsupportedJwtException;
import io.jsonwebtoken.security.SignatureException;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.authentication.WebAuthenticationDetailsSource;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.util.Optional;

@Component
public class JwtAuthenticationFilter extends OncePerRequestFilter {

    public static final String AUTH_ERROR_ATTRIBUTE = "agentsphere.auth.error";

    private static final Logger log = LoggerFactory.getLogger(JwtAuthenticationFilter.class);

    private final JwtService jwtService;
    private final UserRepository userRepository;

    public JwtAuthenticationFilter(
            JwtService jwtService,
            UserRepository userRepository) {

        this.jwtService = jwtService;
        this.userRepository = userRepository;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain)
            throws ServletException, IOException {

        String authorizationHeader =
                request.getHeader("Authorization");

        if (authorizationHeader == null
                || !authorizationHeader.startsWith("Bearer ")) {

            filterChain.doFilter(request, response);
            return;
        }

        String token = authorizationHeader.substring(7).trim();
        if (token.isEmpty()) {
            SecurityContextHolder.clearContext();
            request.setAttribute(AUTH_ERROR_ATTRIBUTE, "Invalid JWT token");
            filterChain.doFilter(request, response);
            return;
        }

        try {
            String email = jwtService.extractUsername(token);

            if (email == null || email.isBlank()) {
                SecurityContextHolder.clearContext();
                request.setAttribute(AUTH_ERROR_ATTRIBUTE, "Invalid JWT token");
            } else if (SecurityContextHolder.getContext().getAuthentication() == null) {

                Optional<User> optionalUser =
                        userRepository.findByEmail(email);

                if (optionalUser.isPresent()
                        && jwtService.isTokenValid(token, optionalUser.get())) {

                    UserPrincipal principal = UserPrincipal.from(optionalUser.get());

                    UsernamePasswordAuthenticationToken authentication =
                            new UsernamePasswordAuthenticationToken(
                                    principal,
                                    null,
                                    principal.getAuthorities()
                            );

                    authentication.setDetails(
                            new WebAuthenticationDetailsSource()
                                    .buildDetails(request)
                    );

                    SecurityContextHolder.getContext()
                            .setAuthentication(authentication);
                } else {
                    SecurityContextHolder.clearContext();
                    request.setAttribute(AUTH_ERROR_ATTRIBUTE, "Invalid or inactive authentication token");
                }
            }

        } catch (ExpiredJwtException exception) {
            SecurityContextHolder.clearContext();
            log.debug("Expired JWT token for {} {}", request.getMethod(), request.getRequestURI());
            request.setAttribute(AUTH_ERROR_ATTRIBUTE, "JWT token has expired");
        } catch (MalformedJwtException | SignatureException | UnsupportedJwtException exception) {
            SecurityContextHolder.clearContext();
            log.warn("Rejected invalid JWT token ({}) for {} {}",
                    exception.getClass().getSimpleName(),
                    request.getMethod(),
                    request.getRequestURI());
            request.setAttribute(AUTH_ERROR_ATTRIBUTE, "Invalid JWT token");
        } catch (JwtException | IllegalArgumentException exception) {
            SecurityContextHolder.clearContext();
            log.warn("JWT validation failed ({}) for {} {}",
                    exception.getClass().getSimpleName(),
                    request.getMethod(),
                    request.getRequestURI());
            request.setAttribute(AUTH_ERROR_ATTRIBUTE, "Invalid JWT token");
        }

        filterChain.doFilter(request, response);
    }
}
