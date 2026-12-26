package com.balancerobot;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication
@EnableScheduling
public class RobotBackendApplication {
    public static void main(String[] args) {
        SpringApplication.run(RobotBackendApplication.class, args);
    }
}
