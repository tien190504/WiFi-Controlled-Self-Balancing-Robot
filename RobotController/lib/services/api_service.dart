import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

import 'mqtt_service.dart';
import 'pid_storage_service.dart';

class ApiService extends ChangeNotifier {
  static final ApiService _instance = ApiService._internal();
  static const _fallbackServerHost = String.fromEnvironment(
    'BALANCE_ROBOT_HOST',
    defaultValue: '',
  );
  static const _defaultServerPort = int.fromEnvironment(
    'BALANCE_ROBOT_API_PORT',
    defaultValue: 8080,
  );
  static const _defaultMqttPort = int.fromEnvironment(
    'BALANCE_ROBOT_MQTT_PORT',
    defaultValue: 1883,
  );
  static const _tokenKey = 'jwt_token';
  static const _serverHostKey = 'server_host';
  static const _serverPortKey = 'api_port';
  static const _mqttPortKey = 'mqtt_port';
  static const _lastDiscoveryKey = 'last_discovery_at';
  static const _serviceName = 'robot_backend';
  static const _emulatorHost = '10.0.2.2';
  static const _discoveryBatchSize = 32;

  factory ApiService() => _instance;
  ApiService._internal();

  String? _serverHost;
  int _serverPort = _defaultServerPort;
  int _mqttPort = _defaultMqttPort;
  String? _token;
  String? _lastError;
  bool _isDiscovering = false;
  DateTime? _lastDiscoveredAt;

  String? get serverHost => _serverHost;
  int get serverPort => _serverPort;
  int get mqttPort => _mqttPort;
  String get baseUrl => hasDiscoveredServer
      ? 'http://$_serverHost:$_serverPort/api'
      : 'Backend unavailable';
  String? get token => _token;
  String? get lastError => _lastError;
  bool get isDiscovering => _isDiscovering;
  bool get hasDiscoveredServer =>
      _serverHost != null && _serverHost!.trim().isNotEmpty;
  String get discoveredEndpointLabel => hasDiscoveredServer
      ? '$_serverHost:$_serverPort'
      : 'Not discovered';

  Future<void> init() async {
    final prefs = await SharedPreferences.getInstance();
    _token = prefs.getString(_tokenKey);
    _serverHost = prefs.getString(_serverHostKey);
    _serverPort = prefs.getInt(_serverPortKey) ?? _defaultServerPort;
    _mqttPort = prefs.getInt(_mqttPortKey) ?? _defaultMqttPort;
    final lastDiscoveryMillis = prefs.getInt(_lastDiscoveryKey);
    if (lastDiscoveryMillis != null) {
      _lastDiscoveredAt = DateTime.fromMillisecondsSinceEpoch(
        lastDiscoveryMillis,
      );
    }
    await discoverBackend();
    notifyListeners();
  }

  bool get isAuthenticated => _token != null;

  Map<String, String> get _headers => {
    'Content-Type': 'application/json',
    if (_token != null) 'Authorization': 'Bearer $_token',
  };

  Future<bool> discoverBackend({bool forceRefresh = false}) async {
    if (_isDiscovering) {
      return hasDiscoveredServer;
    }

    if (!forceRefresh &&
        hasDiscoveredServer &&
        _lastDiscoveredAt != null &&
        DateTime.now().difference(_lastDiscoveredAt!) <
            const Duration(minutes: 5)) {
      return true;
    }

    _isDiscovering = true;
    _lastError = null;
    notifyListeners();

    try {
      final endpoint = await _findBackendEndpoint();
      if (endpoint == null) {
        _lastError = 'Could not find $_serviceName on the current network';
        return hasDiscoveredServer;
      }

      await _persistEndpoint(endpoint);
      await MqttService().updateDiscoveredConfig(
        endpoint.host,
        nextPort: endpoint.mqttPort,
      );
      return true;
    } catch (e) {
      _lastError = 'Could not find $_serviceName\n$e';
      return hasDiscoveredServer;
    } finally {
      _isDiscovering = false;
      notifyListeners();
    }
  }

  Future<bool> login(String username, String password) async {
    _lastError = null;
    try {
      final response = await _sendWithDiscoveryRetry(
        () => http
            .post(
              _apiUri('/auth/login'),
              headers: {'Content-Type': 'application/json'},
              body: jsonEncode({
                'username': username,
                'password': password,
              }),
            )
            .timeout(const Duration(seconds: 8)),
      );

      if (response.statusCode == 200) {
        await _persistAuth(response.body);
        return true;
      }
      _lastError = _extractErrorMessage(response, 'Login failed');
      return false;
    } catch (e) {
      _lastError = 'Cannot reach $baseUrl\n$e';
      debugPrint('Login error: $e');
      return false;
    }
  }

  Future<bool> registerUser(
    String email,
    String username,
    String password,
  ) async {
    _lastError = null;
    try {
      final response = await _sendWithDiscoveryRetry(
        () => http
            .post(
              _apiUri('/auth/register'),
              headers: {'Content-Type': 'application/json'},
              body: jsonEncode({
                'email': email,
                'username': username,
                'password': password,
              }),
            )
            .timeout(const Duration(seconds: 8)),
      );

      if (response.statusCode == 200) {
        await _persistAuth(response.body);
        return true;
      }
      _lastError = _extractErrorMessage(response, 'Registration failed');
      return false;
    } catch (e) {
      _lastError = 'Cannot reach $baseUrl\n$e';
      debugPrint('Register error: $e');
      return false;
    }
  }

  Future<void> logout() async {
    _token = null;
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_tokenKey);
    notifyListeners();
  }

  Future<List<dynamic>> getDevices() async {
    if (!isAuthenticated) return [];

    try {
      final response = await _sendWithDiscoveryRetry(
        () => http
            .get(
              _apiUri('/devices'),
              headers: _headers,
            )
            .timeout(const Duration(seconds: 8)),
      );

      if (response.statusCode == 200) {
        return jsonDecode(response.body) as List<dynamic>;
      }
      return [];
    } catch (e) {
      debugPrint('Get devices error: $e');
      return [];
    }
  }

  Future<bool> registerDevice(String deviceId, String name) async {
    if (!isAuthenticated) return false;

    try {
      final response = await _sendWithDiscoveryRetry(
        () => http
            .post(
              _apiUri('/devices'),
              headers: _headers,
              body: jsonEncode({
                'deviceId': deviceId,
                'name': name,
                'status': 'OFFLINE',
              }),
            )
            .timeout(const Duration(seconds: 8)),
      );

      return response.statusCode == 200;
    } catch (e) {
      debugPrint('Register device error: $e');
      return false;
    }
  }

  Future<PidValues?> getDevicePid(String deviceId) async {
    if (!isAuthenticated) {
      _lastError = 'Not authenticated';
      return null;
    }

    _lastError = null;
    try {
      final response = await _sendWithDiscoveryRetry(
        () => http
            .get(
              _apiUri('/devices/$deviceId/pid'),
              headers: _headers,
            )
            .timeout(const Duration(seconds: 8)),
      );

      if (response.statusCode == 200) {
        final data = jsonDecode(response.body) as Map<String, dynamic>;
        return PidValues.fromJson(data);
      }
      if (response.statusCode == 204) {
        return null;
      }

      _lastError = _extractErrorMessage(response, 'Failed to load PID');
      return null;
    } catch (e) {
      _lastError = 'Cannot reach $baseUrl\n$e';
      debugPrint('Get device PID error: $e');
      return null;
    }
  }

  Future<bool> saveDevicePid(String deviceId, PidValues values) async {
    if (!isAuthenticated) {
      _lastError = 'Not authenticated';
      return false;
    }

    _lastError = null;
    try {
      final response = await _sendWithDiscoveryRetry(
        () => http
            .put(
              _apiUri('/devices/$deviceId/pid'),
              headers: _headers,
              body: jsonEncode(values.toJson()),
            )
            .timeout(const Duration(seconds: 8)),
      );

      if (response.statusCode == 200) {
        return true;
      }

      _lastError = _extractErrorMessage(response, 'Failed to save PID');
      return false;
    } catch (e) {
      _lastError = 'Cannot reach $baseUrl\n$e';
      debugPrint('Save device PID error: $e');
      return false;
    }
  }

  Future<bool> sendRobotControl({
    required String deviceId,
    required double speed,
    required double turn,
    required String mode,
    String source = 'mobile_app',
  }) async {
    if (!isAuthenticated) {
      _lastError = 'Not authenticated';
      return false;
    }

    _lastError = null;
    try {
      final response = await _sendWithDiscoveryRetry(
        () => http
            .post(
              _apiUri('/devices/$deviceId/control'),
              headers: _headers,
              body: jsonEncode({
                'speed': speed,
                'turn': turn,
                'mode': mode,
                'source': source,
              }),
            )
            .timeout(const Duration(seconds: 8)),
      );

      if (response.statusCode == 200) {
        return true;
      }

      _lastError = _extractErrorMessage(
        response,
        'Failed to send robot control command',
      );
      return false;
    } catch (e) {
      _lastError = 'Cannot reach $baseUrl\n$e';
      debugPrint('Robot control error: $e');
      return false;
    }
  }

  Future<void> _persistAuth(String body) async {
    final data = jsonDecode(body) as Map<String, dynamic>;
    _token = data['token'] as String?;
    if (_token == null || _token!.isEmpty) {
      throw const FormatException('Missing token in auth response');
    }
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_tokenKey, _token!);
    notifyListeners();
  }

  Future<http.Response> _sendWithDiscoveryRetry(
    Future<http.Response> Function() requestFactory,
  ) async {
    final discovered = await discoverBackend();
    if (!discovered || !hasDiscoveredServer) {
      throw HttpException('robot_backend is not reachable on this network');
    }

    try {
      return await requestFactory();
    } catch (_) {
      final refreshed = await discoverBackend(forceRefresh: true);
      if (refreshed && hasDiscoveredServer) {
        return requestFactory();
      }
      rethrow;
    }
  }

  Uri _apiUri(String path) {
    if (!hasDiscoveredServer) {
      throw HttpException('robot_backend has not been discovered');
    }
    return Uri.parse('http://$_serverHost:$_serverPort/api$path');
  }

  Future<_DiscoveredBackendEndpoint?> _findBackendEndpoint() async {
    final directCandidates = <String>{
      if (hasDiscoveredServer) _serverHost!,
      if (_fallbackServerHost.isNotEmpty) _fallbackServerHost,
      _emulatorHost,
    };

    for (final host in directCandidates) {
      final endpoint = await _probeHost(host);
      if (endpoint != null) {
        return endpoint;
      }
    }

    final subnetCandidates = await _buildSubnetCandidates(
      excluded: directCandidates,
    );
    for (var index = 0; index < subnetCandidates.length; index += _discoveryBatchSize) {
      final end = index + _discoveryBatchSize < subnetCandidates.length
          ? index + _discoveryBatchSize
          : subnetCandidates.length;
      final batch = subnetCandidates.sublist(index, end);
      final results = await Future.wait(batch.map(_probeHost));
      for (final endpoint in results) {
        if (endpoint != null) {
          return endpoint;
        }
      }
    }

    return null;
  }

  Future<List<String>> _buildSubnetCandidates({required Set<String> excluded}) async {
    if (kIsWeb) {
      return const [];
    }

    final orderedHosts = <String>[];
    final seen = <String>{...excluded};

    void addHost(String host) {
      if (seen.add(host)) {
        orderedHosts.add(host);
      }
    }

    final interfaces = await NetworkInterface.list(
      includeLoopback: false,
      type: InternetAddressType.IPv4,
    );

    for (final interface in interfaces) {
      for (final address in interface.addresses) {
        final ip = address.address;
        if (!_isPrivateIpv4(ip)) {
          continue;
        }

        final octets = ip.split('.');
        if (octets.length != 4) {
          continue;
        }

        final prefix = '${octets[0]}.${octets[1]}.${octets[2]}';
        final ownHost = int.tryParse(octets[3]);

        for (final preferred in const [1, 2, 10, 100, 101, 102, 200, 254]) {
          if (preferred != ownHost) {
            addHost('$prefix.$preferred');
          }
        }

        for (var last = 1; last <= 254; last++) {
          if (last == ownHost) {
            continue;
          }
          addHost('$prefix.$last');
        }
      }
    }

    return orderedHosts;
  }

  Future<_DiscoveredBackendEndpoint?> _probeHost(String host) async {
    try {
      final response = await http
          .get(Uri.parse('http://$host:$_defaultServerPort/api/discovery'))
          .timeout(const Duration(milliseconds: 350));
      if (response.statusCode != 200) {
        return null;
      }

      final data = jsonDecode(response.body);
      if (data is! Map<String, dynamic>) {
        return null;
      }
      if (data['serviceName'] != _serviceName) {
        return null;
      }

      return _DiscoveredBackendEndpoint(
        host: host,
        apiPort: (data['apiPort'] as num?)?.toInt() ?? _defaultServerPort,
        mqttPort: (data['mqttPort'] as num?)?.toInt() ?? _defaultMqttPort,
      );
    } catch (_) {
      return null;
    }
  }

  Future<void> _persistEndpoint(_DiscoveredBackendEndpoint endpoint) async {
    _serverHost = endpoint.host;
    _serverPort = endpoint.apiPort;
    _mqttPort = endpoint.mqttPort;
    _lastDiscoveredAt = DateTime.now();

    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_serverHostKey, endpoint.host);
    await prefs.setInt(_serverPortKey, endpoint.apiPort);
    await prefs.setInt(_mqttPortKey, endpoint.mqttPort);
    await prefs.setInt(
      _lastDiscoveryKey,
      _lastDiscoveredAt!.millisecondsSinceEpoch,
    );
  }

  String _extractErrorMessage(http.Response response, String fallback) {
    try {
      final data = jsonDecode(response.body);
      if (data is Map<String, dynamic>) {
        final error = data['error'];
        if (error is String && error.isNotEmpty) {
          final details = data['details'];
          if (details is Map && details.isNotEmpty) {
            final summary = details.entries
                .map((entry) => '${entry.key}: ${entry.value}')
                .join(', ');
            return '$error ($summary)';
          }
          return error;
        }
      }
    } catch (_) {
      if (response.body.trim().isNotEmpty) {
        return response.body.trim();
      }
    }
    return '$fallback (${response.statusCode})';
  }

  bool _isPrivateIpv4(String address) {
    final octets = address.split('.');
    if (octets.length != 4) {
      return false;
    }

    final first = int.tryParse(octets[0]);
    final second = int.tryParse(octets[1]);
    if (first == null || second == null) {
      return false;
    }

    return first == 10 ||
        (first == 172 && second >= 16 && second <= 31) ||
        (first == 192 && second == 168);
  }
}

class _DiscoveredBackendEndpoint {
  const _DiscoveredBackendEndpoint({
    required this.host,
    required this.apiPort,
    required this.mqttPort,
  });

  final String host;
  final int apiPort;
  final int mqttPort;
}
