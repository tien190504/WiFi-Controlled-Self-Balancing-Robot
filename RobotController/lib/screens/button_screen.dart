import 'package:flutter/material.dart';

import '../services/mqtt_service.dart';
import '../services/robot_control_service.dart';
import '../theme/app_theme.dart';
import '../widgets/dpad_view.dart';
import '../widgets/gauge_view.dart';

class ButtonScreen extends StatelessWidget {
  const ButtonScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: MqttService(),
      builder: (context, _) {
        final mqtt = MqttService();
        return LayoutBuilder(
          builder: (context, constraints) {
            final compact = constraints.maxHeight < 520;
            final controlHeight = compact ? 260.0 : 340.0;
            final gaugeHeight = compact ? 180.0 : 240.0;
            final padding = compact ? 12.0 : 16.0;

            return SingleChildScrollView(
              padding: EdgeInsets.symmetric(vertical: compact ? 8 : 12),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    flex: 42,
                    child: Padding(
                      padding: EdgeInsets.all(padding),
                      child: SizedBox(
                        height: controlHeight,
                        child: DPadView(
                          onDPadPress: (direction, pressed) {
                            double speed = 0;
                            double turn = 0;
                            if (pressed) {
                              switch (direction) {
                                case DPadDirection.up:
                                  speed = 1.0;
                                  break;
                                case DPadDirection.down:
                                  speed = -1.0;
                                  break;
                                case DPadDirection.left:
                                  turn = -1.0;
                                  break;
                                case DPadDirection.right:
                                  turn = 1.0;
                                  break;
                                case DPadDirection.none:
                                  break;
                              }
                            }
                            RobotControlService().sendMovement(
                              speed: speed,
                              turn: turn,
                              mode: 'button',
                            );
                          },
                        ),
                      ),
                    ),
                  ),
                  Expanded(
                    flex: 58,
                    child: Padding(
                      padding: EdgeInsets.fromLTRB(0, padding, padding, padding),
                      child: _buildDataPanel(
                        mqtt,
                        compact: compact,
                        gaugeHeight: gaugeHeight,
                      ),
                    ),
                  ),
                ],
              ),
            );
          },
        );
      },
    );
  }

  Widget _buildDataPanel(
    MqttService mqtt, {
    required bool compact,
    required double gaugeHeight,
  }) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        SizedBox(
          height: gaugeHeight,
          child: Row(
            children: [
              Expanded(
                child: Padding(
                  padding: EdgeInsets.all(compact ? 2 : 4),
                  child: GaugeView(
                    label: 'ANGLE',
                    unit: 'deg',
                    minValue: -45,
                    maxValue: 45,
                    value: mqtt.angle,
                  ),
                ),
              ),
              Expanded(
                child: Padding(
                  padding: EdgeInsets.all(compact ? 2 : 4),
                  child: GaugeView(
                    label: 'SPEED',
                    unit: '%',
                    minValue: 0,
                    maxValue: 100,
                    value: mqtt.speed,
                  ),
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 12),
        Container(
          width: double.infinity,
          margin: EdgeInsets.symmetric(horizontal: compact ? 10 : 16),
          padding: EdgeInsets.all(compact ? 10 : 12),
          decoration: BoxDecoration(
            color: AppColors.surface,
            borderRadius: BorderRadius.circular(8),
          ),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Text(
                'X: ${mqtt.sensorX.toStringAsFixed(1)} deg',
                style: AppTextStyles.dataValue(),
              ),
              Text(
                'Y: ${mqtt.sensorY.toStringAsFixed(1)} deg',
                style: AppTextStyles.dataValue(),
              ),
              Text(
                'Z: ${mqtt.sensorZ.toStringAsFixed(1)} deg',
                style: AppTextStyles.dataValue(),
              ),
            ],
          ),
        ),
        const SizedBox(height: 12),
        Padding(
          padding: EdgeInsets.symmetric(horizontal: compact ? 10 : 16),
          child: Text(
            !mqtt.isConnected
                ? 'APP MQTT OFFLINE'
                : mqtt.isRobotConnected
                ? 'ROBOT ONLINE'
                : 'APP LINK OK / ROBOT OFFLINE',
            textAlign: TextAlign.center,
            style: TextStyle(
              color: !mqtt.isConnected
                  ? AppColors.danger
                  : mqtt.isRobotConnected
                  ? AppColors.success
                  : AppColors.secondaryAccent,
              fontSize: compact ? 12 : 13,
            ),
          ),
        ),
      ],
    );
  }
}
