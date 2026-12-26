package com.balancerobot.service;

import com.balancerobot.dto.DeviceDto;
import com.balancerobot.entity.Device;
import com.balancerobot.entity.TelemetryData;
import com.balancerobot.entity.User;
import com.balancerobot.repository.DeviceRepository;
import com.balancerobot.repository.TelemetryRepository;
import com.balancerobot.repository.UserRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

@Service
@RequiredArgsConstructor
public class DeviceService {
    private static final long DEVICE_ONLINE_WINDOW_SECONDS = 15;

    private final DeviceRepository deviceRepo;
    private final TelemetryRepository telemetryRepo;
    private final UserRepository userRepo;

    @Transactional
    public DeviceDto.Response register(Long userId, DeviceDto.RegisterRequest req) {
        User user = userRepo.findById(userId)
                .orElseThrow(() -> new IllegalArgumentException("User not found"));

        if (deviceRepo.existsByDeviceId(req.getDeviceId())) {
            throw new IllegalArgumentException("Device ID already registered");
        }

        Device device = Device.builder()
                .deviceId(req.getDeviceId())
                .name(req.getName())
                .secretKey(UUID.randomUUID().toString())
                .owner(user)
                .build();
        return toResponse(deviceRepo.save(device));
    }

    public List<DeviceDto.Response> getAll(Long userId) {
        return deviceRepo.findByOwnerId(userId).stream()
                .map(this::toResponse).toList();
    }

    public DeviceDto.Response getStatus(Long userId, Long deviceId) {
        Device device = deviceRepo.findById(deviceId)
                .filter(d -> d.getOwner().getId().equals(userId))
                .orElseThrow(() -> new IllegalArgumentException("Device not found"));
        return toResponse(device);
    }

    public Device getOwnedDeviceByDeviceId(Long userId, String deviceId) {
        return deviceRepo.findByDeviceId(deviceId)
                .filter(d -> d.getOwner().getId().equals(userId))
                .orElseThrow(() -> new IllegalArgumentException("Device not found"));
    }

    @Transactional
    public void delete(Long userId, Long deviceId) {
        Device device = deviceRepo.findById(deviceId)
                .filter(d -> d.getOwner().getId().equals(userId))
                .orElseThrow(() -> new IllegalArgumentException("Device not found"));
        deviceRepo.delete(device);
    }

    private DeviceDto.Response toResponse(Device d) {
        DeviceConnectionSnapshot snapshot = resolveConnectionSnapshot(d);
        String resolvedStatus = "ERROR".equalsIgnoreCase(d.getStatus())
                ? d.getStatus()
                : snapshot.connected() ? "ONLINE" : "OFFLINE";

        return DeviceDto.Response.builder()
                .id(d.getId())
                .deviceId(d.getDeviceId())
                .name(d.getName())
                .status(resolvedStatus)
                .connected(snapshot.connected())
                .wifiConnected(snapshot.wifiConnected())
                .mqttConnected(snapshot.mqttConnected())
                .wifiRssi(snapshot.wifiRssi())
                .lastSeen(d.getLastSeen() != null ? d.getLastSeen().toString() : null)
                .createdAt(d.getCreatedAt() != null ? d.getCreatedAt().toString() : null)
                .build();
    }

    private DeviceConnectionSnapshot resolveConnectionSnapshot(Device device) {
        LocalDateTime freshCutoff = LocalDateTime.now().minusSeconds(DEVICE_ONLINE_WINDOW_SECONDS);
        boolean freshLastSeen = device.getLastSeen() != null && !device.getLastSeen().isBefore(freshCutoff);
        Optional<TelemetryData> latestTelemetry = telemetryRepo.findFirstByDeviceIdOrderByRecordedAtDesc(device.getId());

        if (latestTelemetry.isEmpty()) {
            return new DeviceConnectionSnapshot(false, false, false, null);
        }

        TelemetryData telemetry = latestTelemetry.get();
        boolean freshTelemetry = telemetry.getRecordedAt() != null && !telemetry.getRecordedAt().isBefore(freshCutoff);
        boolean wifiConnected = freshTelemetry && Boolean.TRUE.equals(telemetry.getWifiConnected());
        boolean mqttConnected = freshTelemetry && Boolean.TRUE.equals(telemetry.getMqttConnected());
        boolean connected = freshLastSeen && wifiConnected && mqttConnected;

        return new DeviceConnectionSnapshot(
                connected,
                wifiConnected,
                mqttConnected,
                freshTelemetry ? telemetry.getWifiRssi() : null);
    }

    private record DeviceConnectionSnapshot(
            boolean connected,
            boolean wifiConnected,
            boolean mqttConnected,
            Integer wifiRssi) {
    }
}
