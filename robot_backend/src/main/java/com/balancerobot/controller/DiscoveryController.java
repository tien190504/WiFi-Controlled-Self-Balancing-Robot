package com.balancerobot.controller;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

@RestController
@RequestMapping("/api/discovery")
public class DiscoveryController {

    @Value("${spring.application.name}")
    private String applicationName;

    @Value("${server.port}")
    private int apiPort;

    @Value("${robot-backend.mqtt.port}")
    private int mqttPort;

    @Value("${mqtt.topics.control-move}")
    private String controlMoveTopic;

    @GetMapping
    public ResponseEntity<Map<String, Object>> discovery(HttpServletRequest request) {
        return ResponseEntity.ok(Map.of(
                "serviceName", applicationName,
                "apiPort", apiPort,
                "mqttPort", mqttPort,
                "host", request.getServerName(),
                "apiBasePath", "/api",
                "controlEndpoint", "/api/devices/{deviceId}/control",
                "controlTopic", controlMoveTopic + "/{deviceId}"));
    }
}
