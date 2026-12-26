import 'dart:async';

import 'api_service.dart';
import 'mqtt_service.dart';

class RobotControlService {
  static final RobotControlService _instance = RobotControlService._internal();
  static const _minSendInterval = Duration(milliseconds: 75);
  static const _invertDriveDirection = true;

  factory RobotControlService() => _instance;
  RobotControlService._internal();

  Timer? _scheduledSend;
  _QueuedCommand? _pendingCommand;
  DateTime _lastSentAt = DateTime.fromMillisecondsSinceEpoch(0);

  Future<void> sendMovement({
    required double speed,
    required double turn,
    required String mode,
    bool flush = false,
  }) async {
    final deviceId = MqttService().deviceId;
    if (deviceId == null || deviceId.isEmpty) {
      return;
    }

    final command = _QueuedCommand(
      deviceId: deviceId,
      speed: _round(_invertDriveDirection ? -speed : speed),
      turn: _round(turn),
      mode: mode,
    );

    final elapsed = DateTime.now().difference(_lastSentAt);
    if (flush || elapsed >= _minSendInterval) {
      await _dispatch(command);
      return;
    }

    _pendingCommand = command;
    _scheduledSend?.cancel();
    _scheduledSend = Timer(_minSendInterval - elapsed, () {
      final next = _pendingCommand;
      _pendingCommand = null;
      if (next != null) {
        unawaited(_dispatch(next));
      }
    });
  }

  Future<void> stop({String mode = 'manual'}) {
    return sendMovement(speed: 0, turn: 0, mode: mode, flush: true);
  }

  Future<void> _dispatch(_QueuedCommand command) async {
    _scheduledSend?.cancel();
    _scheduledSend = null;
    _pendingCommand = null;
    _lastSentAt = DateTime.now();

    final sentViaBackend = await ApiService().sendRobotControl(
      deviceId: command.deviceId,
      speed: command.speed,
      turn: command.turn,
      mode: command.mode,
    );

    if (sentViaBackend) {
      return;
    }

    final mqtt = MqttService();
    if (!mqtt.isConnected || mqtt.deviceId == null || mqtt.deviceId!.isEmpty) {
      return;
    }

    mqtt.publish(mqtt.topicControlMove, {
      'deviceId': command.deviceId,
      'speed': command.speed,
      'turn': command.turn,
      'mode': command.mode,
      'source': 'mobile_app_fallback',
    });
  }

  double _round(double value) {
    return (value * 100).roundToDouble() / 100;
  }
}

class _QueuedCommand {
  const _QueuedCommand({
    required this.deviceId,
    required this.speed,
    required this.turn,
    required this.mode,
  });

  final String deviceId;
  final double speed;
  final double turn;
  final String mode;
}
