
package com.agentsphere.backend.service;

import com.agentsphere.backend.entity.User;

import java.util.Optional;

public interface UserService {

    User registerUser(User user);

    Optional<User> findByEmail(String email);

    boolean existsByEmail(String email);
}
