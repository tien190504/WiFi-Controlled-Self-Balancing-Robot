import 'dart:async';

import 'package:flutter/material.dart';
import 'package:sensors_plus/sensors_plus.dart';

import '../services/mqtt_service.dart';
import '../services/robot_control_service.dart';
import '../theme/app_theme.dart';
import '../widgets/gauge_view.dart';
import '../widgets/tilt_view.dart';

class GravityScreen extends StatefulWidget {
  const GravityScreen({super.key});

  @override
  State<GravityScreen> createState() => _GravityScreenState();
}

class _GravityScreenState extends State<GravityScreen> {
  StreamSubscription? _accelSub;
  double _tiltX = 0;
  double _tiltY = 0;
  double _pitch = 0;
  double _roll = 0;
  double _yaw = 0;
  double _sensitivity = 1.5;
  static const double _maxTiltAngle = 45;
  static const double _deadzone = 0.1;

  @override
  void initState() {
    super.initState();
    _accelSub = accelerometerEventStream().listen((event) {
      _roll = event.x;
      _pitch = event.y;
      _yaw = event.z;

      var normTurn = (_roll / _maxTiltAngle * _sensitivity).clamp(-1.0, 1.0);
      var normSpeed = (_pitch / _maxTiltAngle * _sensitivity).clamp(-1.0, 1.0);

      if (normTurn.abs() < _deadzone) normTurn = 0;
      if (normSpeed.abs() < _deadzone) normSpeed = 0;

      setState(() {
        _tiltX = normTurn;
        _tiltY = -normSpeed;
      });

      unawaited(
        RobotControlService().sendMovement(
          speed: normSpeed,
          turn: normTurn,
          mode: 'gravity',
        ),
      );
    });
  }

  @override
  void dispose() {
    _accelSub?.cancel();
    unawaited(RobotControlService().stop(mode: 'gravity'));
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: MqttService(),
      builder: (context, _) {
        final mqtt = MqttService();
        return LayoutBuilder(
          builder: (context, constraints) {
            final compact = constraints.maxHeight < 520;
            final tiltHeight = compact ? 260.0 : 340.0;
            final gaugeHeight = compact ? 180.0 : 240.0;
            final padding = compact ? 12.0 : 16.0;

            return SingleChildScrollView(
              padding: EdgeInsets.symmetric(vertical: compact ? 8 : 12),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    flex: compact ? 38 : 42,
                    child: Padding(
                      padding: EdgeInsets.all(padding),
                      child: SizedBox(
                        height: tiltHeight,
                        child: TiltView(tiltX: _tiltX, tiltY: _tiltY),
                      ),
                    ),
                  ),
                  Expanded(
                    flex: compact ? 62 : 58,
                    child: Padding(
                      padding: EdgeInsets.fromLTRB(0, padding, padding, padding),
                      child: Column(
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
                            margin: EdgeInsets.symmetric(
                              horizontal: compact ? 10 : 16,
                            ),
                            padding: EdgeInsets.all(compact ? 8 : 10),
                            decoration: BoxDecoration(
                              color: AppColors.surface,
                              borderRadius: BorderRadius.circular(8),
                            ),
                            child: FittedBox(
                              fit: BoxFit.scaleDown,
                              child: Column(
                                mainAxisAlignment: MainAxisAlignment.center,
                                children: [
                                  Text(
                                    'Pitch: ${_pitch.toStringAsFixed(1)} deg',
                                    style: AppTextStyles.dataValue(),
                                  ),
                                  Text(
                                    'Roll: ${_roll.toStringAsFixed(1)} deg',
                                    style: AppTextStyles.dataValue(),
                                  ),
                                  Text(
                                    'Yaw: ${_yaw.toStringAsFixed(1)} deg',
                                    style: AppTextStyles.dataValue(),
                                  ),
                                ],
                              ),
                            ),
                          ),
                          const SizedBox(height: 12),
                          Container(
                            width: double.infinity,
                            margin: EdgeInsets.symmetric(
                              horizontal: compact ? 10 : 16,
                            ),
                            padding: EdgeInsets.fromLTRB(
                              compact ? 8 : 12,
                              compact ? 8 : 12,
                              compact ? 8 : 12,
                              compact ? 4 : 8,
                            ),
                            decoration: BoxDecoration(
                              color: AppColors.surface,
                              borderRadius: BorderRadius.circular(8),
                            ),
                            child: Column(
                              children: [
                                Text(
                                  'Sensitivity: ${_sensitivity.toStringAsFixed(1)}x',
                                  style: AppTextStyles.caption(),
                                ),
                                Slider(
                                  value: _sensitivity,
                                  min: 0.5,
                                  max: 3.0,
                                  divisions: 25,
                                  onChanged: (v) =>
                                      setState(() => _sensitivity = v),
                                ),
                              ],
                            ),
                          ),
                          const SizedBox(height: 12),
                          Padding(
                            padding: EdgeInsets.symmetric(
                              horizontal: compact ? 10 : 16,
                            ),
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
}
