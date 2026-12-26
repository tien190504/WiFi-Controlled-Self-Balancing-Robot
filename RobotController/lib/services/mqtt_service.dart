import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:mqtt_client/mqtt_client.dart';
import 'package:mqtt_client/mqtt_server_client.dart';
import 'package:shared_preferences/shared_preferences.dart';

class MqttService extends ChangeNotifier {
  static final MqttService _instance = MqttService._internal();
  static const _defaultBrokerHost = String.fromEnvironment(
    'BALANCE_ROBOT_HOST',
    defaultValue: '',
  );
  static const _defaultBrokerPort = int.fromEnvironment(
    'BALANCE_ROBOT_MQTT_PORT',
    defaultValue: 1883,
  );
  static const _robotPresenceTimeout = Duration(seconds: 15);
  static const _brokerHostKey = 'server_host';
  static const _brokerPortKey = 'mqtt_port';

  factory MqttService() => _instance;
  MqttService._internal();

  MqttServerClient? _client;
  bool _isConnected = false;
  bool _isConnecting = false;
  String? _lastError;
  Timer? _presenceTimer;
  DateTime? _lastRobotStateAt;
  bool _robotWifiConnected = false;
  bool _robotMqttConnected = false;
  int? _robotWifiRssi;
  bool _lastPresenceState = false;

  String brokerUrl = _defaultBrokerHost;
  int port = _defaultBrokerPort;
  String? _deviceId;

  String? get deviceId => _deviceId;

  Future<void> init() async {
    final prefs = await SharedPreferences.getInstance();
    brokerUrl = prefs.getString(_brokerHostKey) ?? _defaultBrokerHost;
    port = prefs.getInt(_brokerPortKey) ?? _defaultBrokerPort;
    notifyListeners();
  }

  Future<void> updateDiscoveredConfig(
    String host, {
    required int nextPort,
  }) async {
    final normalizedHost = host.trim();
    if (normalizedHost.isEmpty) {
      return;
    }

    final hasChanged = brokerUrl != normalizedHost || port != nextPort;
    if (hasChanged && (_isConnected || _isConnecting)) {
      disconnect();
    }

    final prefs = await SharedPreferences.getInstance();
    brokerUrl = normalizedHost;
    port = nextPort;
    await prefs.setString(_brokerHostKey, brokerUrl);
    await prefs.setInt(_brokerPortKey, port);
    notifyListeners();
  }

  void setDeviceId(String id) {
    final previousDeviceId = _deviceId;
    _deviceId = id;

    if (_isConnected) {
      if (previousDeviceId != null && previousDeviceId.isNotEmpty) {
        _unsubscribeDeviceTopics(previousDeviceId);
      }
      _subscribeAll();
    }

    _resetDeviceTelemetry();
    notifyListeners();
  }

  double angle = 0;
  double speed = 0;
  double balanceTrim = 0;
  double sensorX = 0;
  double sensorY = 0;
  double sensorZ = 0;

  final List<double> waveformData = [];
  static const int maxWaveformPoints = 300;

  String get topicPidAngle => 'robot/pid/angle/$_deviceId';
  String get topicPidSpeed => 'robot/pid/speed/$_deviceId';
  String get topicControlMove => 'robot/control/move/$_deviceId';
  String get topicStateAngle => 'robot/state/angle/$_deviceId';
  String get topicStateSensors => 'robot/state/sensors/$_deviceId';
  String get topicStateSpeed => 'robot/state/speed/$_deviceId';
  String get topicStateFull => 'robot/state/full/$_deviceId';

  bool get isConnected => _isConnected;
  bool get isConnecting => _isConnecting;
  String? get lastError => _lastError;
  bool get hasRecentRobotState =>
      _lastRobotStateAt != null &&
      DateTime.now().difference(_lastRobotStateAt!) <= _robotPresenceTimeout;
  bool get robotWifiConnected => hasRecentRobotState && _robotWifiConnected;
  bool get robotMqttConnected => hasRecentRobotState && _robotMqttConnected;
  bool get isRobotConnected => robotWifiConnected && robotMqttConnected;
  int? get robotWifiRssi => hasRecentRobotState ? _robotWifiRssi : null;

  Future<String?> connect() async {
    if (_isConnected) return null;
    if (_isConnecting) return 'Already connecting...';
    if (brokerUrl.trim().isEmpty) {
      _lastError = 'Broker host is unavailable';
      notifyListeners();
      return _lastError;
    }

    _isConnecting = true;
    _lastError = null;
    notifyListeners();

    final clientId = 'RobotController_${DateTime.now().millisecondsSinceEpoch}';
    _client = MqttServerClient(brokerUrl, clientId)
      ..port = port
      ..keepAlivePeriod = 20
      ..connectTimeoutPeriod = 5000
      ..autoReconnect = false
      ..onDisconnected = _onDisconnected
      ..onConnected = _onConnected
      ..logging(on: false);

    _client!.connectionMessage = MqttConnectMessage()
        .withClientIdentifier(clientId)
        .startClean()
        .withWillQos(MqttQos.atMostOnce);

    try {
      await _client!.connect().timeout(
        const Duration(seconds: 5),
        onTimeout: () {
          _client?.disconnect();
          throw TimeoutException('Connection timed out after 5 seconds');
        },
      );
    } catch (e) {
      debugPrint('MQTT connect error: $e');
      _isConnected = false;
      _isConnecting = false;
      _lastError = e.toString();
      _client = null;
      notifyListeners();
      return 'Cannot connect to $brokerUrl:$port\n${e.toString().replaceAll('Exception: ', '')}';
    }

    if (_client?.connectionStatus?.state == MqttConnectionState.connected) {
      _isConnected = true;
      _isConnecting = false;
      _lastError = null;
      _subscribeAll();
      _client!.updates?.listen(_onMessage);
      _ensurePresenceTimer();
      notifyListeners();
      return null;
    }

    _isConnected = false;
    _isConnecting = false;
    final reason =
        _client?.connectionStatus?.returnCode?.toString() ?? 'Unknown';
    _lastError = 'Connection refused: $reason';
    _client = null;
    notifyListeners();
    return _lastError;
  }

  void disconnect() {
    _stopPresenceTimer();
    _resetDeviceTelemetry();
    _client?.disconnect();
    _client = null;
    _isConnected = false;
    _isConnecting = false;
    notifyListeners();
  }

  void _onConnected() {
    _isConnected = true;
    _isConnecting = false;
    _ensurePresenceTimer();
    notifyListeners();
  }

  void _onDisconnected() {
    _stopPresenceTimer();
    _resetDeviceTelemetry();
    _isConnected = false;
    _isConnecting = false;
    notifyListeners();
  }

  void _subscribeAll() {
    if (_deviceId == null || _deviceId!.isEmpty) return;
    _client?.subscribe(topicStateAngle, MqttQos.atMostOnce);
    _client?.subscribe(topicStateSensors, MqttQos.atMostOnce);
    _client?.subscribe(topicStateSpeed, MqttQos.atMostOnce);
    _client?.subscribe(topicStateFull, MqttQos.atMostOnce);
  }

  void _unsubscribeDeviceTopics(String deviceId) {
    _client?.unsubscribe('robot/state/angle/$deviceId');
    _client?.unsubscribe('robot/state/sensors/$deviceId');
    _client?.unsubscribe('robot/state/speed/$deviceId');
    _client?.unsubscribe('robot/state/full/$deviceId');
  }

  void _onMessage(List<MqttReceivedMessage<MqttMessage>> messages) {
    for (final msg in messages) {
      final payload = MqttPublishPayload.bytesToStringAsString(
        (msg.payload as MqttPublishMessage).payload.message,
      );
      try {
        final json = jsonDecode(payload) as Map<String, dynamic>;
        if (msg.topic == topicStateAngle) {
          angle = (json['angle'] as num?)?.toDouble() ?? 0;
          balanceTrim =
              (json['balanceTrim'] as num?)?.toDouble() ?? balanceTrim;
          _pushWaveformPoint(angle);
        } else if (msg.topic == topicStateSpeed) {
          speed = (json['speed'] as num?)?.toDouble() ?? 0;
        } else if (msg.topic == topicStateSensors) {
          sensorX = (json['x'] as num?)?.toDouble() ?? 0;
          sensorY = (json['y'] as num?)?.toDouble() ?? 0;
          sensorZ = (json['z'] as num?)?.toDouble() ?? 0;
        } else if (msg.topic == topicStateFull) {
          angle = (json['angle'] as num?)?.toDouble() ?? angle;
          speed = (json['speed'] as num?)?.toDouble() ?? speed;
          balanceTrim =
              (json['balanceTrim'] as num?)?.toDouble() ?? balanceTrim;
          sensorX = (json['x'] as num?)?.toDouble() ?? sensorX;
          sensorY = (json['y'] as num?)?.toDouble() ?? sensorY;
          sensorZ = (json['z'] as num?)?.toDouble() ?? sensorZ;
          _robotWifiConnected = json['wifiConnected'] == true;
          _robotMqttConnected = json['mqttConnected'] == true;
          _robotWifiRssi = (json['wifiRssi'] as num?)?.toInt();
          _lastRobotStateAt = DateTime.now();
          _lastPresenceState = isRobotConnected;
        }
        notifyListeners();
      } catch (e) {
        debugPrint('MQTT parse error: $e');
      }
    }
  }

  bool publish(String topic, Map<String, dynamic> data) {
    if (!_isConnected || _client == null) {
      return false;
    }
    final builder = MqttClientPayloadBuilder();
    builder.addString(jsonEncode(data));
    _client!.publishMessage(topic, MqttQos.atMostOnce, builder.payload!);
    return true;
  }

  void clearWaveform() {
    waveformData.clear();
    notifyListeners();
  }

  void _pushWaveformPoint(double value) {
    waveformData.add(value.clamp(-30.0, 30.0));
    if (waveformData.length > maxWaveformPoints) {
      waveformData.removeAt(0);
    }
  }

  void _resetDeviceTelemetry() {
    angle = 0;
    speed = 0;
    balanceTrim = 0;
    sensorX = 0;
    sensorY = 0;
    sensorZ = 0;
    waveformData.clear();
    _lastRobotStateAt = null;
    _robotWifiConnected = false;
    _robotMqttConnected = false;
    _robotWifiRssi = null;
    _lastPresenceState = false;
  }

  void _ensurePresenceTimer() {
    _lastPresenceState = isRobotConnected;
    _presenceTimer ??= Timer.periodic(const Duration(seconds: 1), (_) {
      final currentPresence = isRobotConnected;
      if (currentPresence != _lastPresenceState) {
        _lastPresenceState = currentPresence;
        notifyListeners();
      }
    });
  }

  void _stopPresenceTimer() {
    _presenceTimer?.cancel();
    _presenceTimer = null;
  }
}
