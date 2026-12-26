package com.balancerobot.service;

import com.balancerobot.dto.RobotControlDto;
import com.balancerobot.entity.Device;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.util.LinkedHashMap;
import java.util.Map;

@Service
@RequiredArgsConstructor
public class RobotControlService {

    private final DeviceService deviceService;
    private final MqttPublishService mqttPublishService;

    public RobotControlDto.MoveResponse sendMoveCommand(Long userId, String deviceId, RobotControlDto.MoveRequest request) {
        Device device = deviceService.getOwnedDeviceByDeviceId(userId, deviceId);
        double speed = roundToHundredths(request.getSpeed());
        double turn = roundToHundredths(request.getTurn());
        String mode = normalize(request.getMode(), "manual");
        String source = normalize(request.getSource(), "mobile_app");
        String issuedAt = LocalDateTime.now().toString();

        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("deviceId", device.getDeviceId());
        payload.put("speed", speed);
        payload.put("turn", turn);
        payload.put("mode", mode);
        payload.put("source", source);
        payload.put("issuedAt", issuedAt);

        String topic = mqttPublishService.controlTopicForDevice(device.getDeviceId());
        boolean published = mqttPublishService.publishControlCommand(device.getDeviceId(), payload);
        if (!published) {
            throw new IllegalStateException("Robot control channel is unavailable");
        }

        return RobotControlDto.MoveResponse.builder()
                .deviceId(device.getDeviceId())
                .topic(topic)
                .speed(speed)
                .turn(turn)
                .mode(mode)
                .source(source)
                .deviceStatus(device.getStatus())
                .issuedAt(issuedAt)
                .build();
    }

    private double roundToHundredths(double value) {
        return Math.round(value * 100.0) / 100.0;
    }

    private String normalize(String value, String fallback) {
        if (value == null || value.isBlank()) {
            return fallback;
        }
        return value.trim();
    }
}
