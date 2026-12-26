package com.balancerobot.dto;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;

public class RobotControlDto {

    @Getter
    @Setter
    @NoArgsConstructor
    @AllArgsConstructor
    public static class MoveRequest {
        @NotNull
        @DecimalMin(value = "-1.0")
        @DecimalMax(value = "1.0")
        private Double speed;

        @NotNull
        @DecimalMin(value = "-1.0")
        @DecimalMax(value = "1.0")
        private Double turn;

        private String mode;
        private String source;
    }

    @Getter
    @Setter
    @NoArgsConstructor
    @AllArgsConstructor
    @Builder
    public static class MoveResponse {
        private String deviceId;
        private String topic;
        private Double speed;
        private Double turn;
        private String mode;
        private String source;
        private String deviceStatus;
        private String issuedAt;
    }
}
