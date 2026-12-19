package com.agentsphere.backend.config;

import com.agentsphere.backend.service.AiServiceClient;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.web.client.RestClient;

@Configuration
public class AiServiceConfig {

    @Bean
    public AiServiceClient aiServiceClient(Environment environment) {

        RestClient.Builder restClientBuilder = RestClient.builder();

        return new AiServiceClient(
                restClientBuilder,
                environment.getProperty(
                        "app.ai-service.base-url",
                        "http://localhost:5000/api/v1"
                ),
                environment.getProperty(
                        "app.ai-service.internal-token",
                        ""
                )
        );
    }
}
