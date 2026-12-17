
package com.agentsphere.backend.service;

import com.agentsphere.backend.dto.request.LoginRequest;
import com.agentsphere.backend.dto.response.LoginResponse;

public interface AuthService {

    LoginResponse login(LoginRequest request);
}
