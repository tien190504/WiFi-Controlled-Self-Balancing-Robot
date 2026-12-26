import 'dart:async';

import 'package:esp_smartconfig/esp_smartconfig.dart';
import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

class WifiProvisioningService extends ChangeNotifier {
  static final WifiProvisioningService _instance =
      WifiProvisioningService._internal();
  static const _lastSsidKey = 'provision_last_ssid';
  static const _lastBssidKey = 'provision_last_bssid';
  static const _defaultBssid = '00:00:00:00:00:00';

  factory WifiProvisioningService() => _instance;
  WifiProvisioningService._internal();

  Provisioner? _provisioner;
  StreamSubscription<ProvisioningResponse>? _subscription;
  Timer? _timeoutTimer;

  bool _isProvisioning = false;
  String _statusMessage = 'Ready to send Wi-Fi credentials to ESP32.';
  Object? _lastError;
  ProvisioningResponse? _lastResponse;
  String _savedSsid = '';
  String _savedBssid = '';

  bool get isProvisioning => _isProvisioning;
  String get statusMessage => _statusMessage;
  Object? get lastError => _lastError;
  ProvisioningResponse? get lastResponse => _lastResponse;
  String get savedSsid => _savedSsid;
  String get savedBssid => _savedBssid;
  bool get hasSuccess => _lastResponse != null;

  void resetStatus() {
    _lastError = null;
    _lastResponse = null;
    _isProvisioning = false;
    _statusMessage = 'Ready to send Wi-Fi credentials to ESP32.';
    notifyListeners();
  }

  Future<void> loadSavedNetwork() async {
    final prefs = await SharedPreferences.getInstance();
    _savedSsid = prefs.getString(_lastSsidKey) ?? '';
    _savedBssid = prefs.getString(_lastBssidKey) ?? '';
    notifyListeners();
  }

  Future<void> start({
    required String ssid,
    String? password,
    String? bssid,
    Duration timeout = const Duration(seconds: 45),
  }) async {
    final normalizedSsid = ssid.trim();
    final normalizedPassword = password?.trim() ?? '';
    final normalizedBssid = _normalizeBssid(bssid);

    if (normalizedSsid.isEmpty) {
      throw const FormatException('SSID is required');
    }

    await _disposeProvisioner();

    _lastError = null;
    _lastResponse = null;
    _isProvisioning = true;
    _statusMessage =
        'Broadcasting Wi-Fi credentials. Keep the robot powered on and near the phone.';
    notifyListeners();

    await _persistDraft(normalizedSsid, normalizedBssid);

    final provisioner = Provisioner.espTouch();
    _provisioner = provisioner;
    _subscription = provisioner.listen(
      (response) {
        _lastResponse = response;
        _lastError = null;
        _isProvisioning = false;
        _statusMessage =
            'ESP32 acknowledged the Wi-Fi credentials. Wait a few seconds for MQTT to reconnect.';
        notifyListeners();
        unawaited(_disposeProvisioner());
      },
      onError: (Object error, StackTrace stackTrace) {
        _lastError = error;
        _isProvisioning = false;
        _statusMessage =
            'SmartConfig failed. Check that the phone is on the target Wi-Fi and try again.';
        notifyListeners();
        unawaited(_disposeProvisioner());
      },
    );

    try {
      await provisioner.start(
        ProvisioningRequest.fromStrings(
          ssid: normalizedSsid,
          bssid: normalizedBssid,
          password: normalizedPassword.isEmpty ? null : normalizedPassword,
        ),
      );
    } catch (error) {
      _lastError = error;
      _isProvisioning = false;
      _statusMessage =
          'Could not start SmartConfig broadcast. Check the Wi-Fi details and try again.';
      notifyListeners();
      await _disposeProvisioner();
      rethrow;
    }

    _timeoutTimer = Timer(timeout, () {
      if (!_isProvisioning) {
        return;
      }

      _lastError = TimeoutException(
        'No ESP32 response after ${timeout.inSeconds} seconds',
      );
      _isProvisioning = false;
      _statusMessage =
          'No response from the robot yet. Make sure the ESP32 has entered SmartConfig mode.';
      notifyListeners();
      unawaited(_disposeProvisioner());
    });
  }

  Future<void> stop({bool silent = false}) async {
    final wasProvisioning = _isProvisioning;
    _isProvisioning = false;
    await _disposeProvisioner();
    if (wasProvisioning && !silent) {
      _statusMessage = 'SmartConfig broadcast stopped.';
      notifyListeners();
    }
  }

  Future<void> _persistDraft(String ssid, String bssid) async {
    final prefs = await SharedPreferences.getInstance();
    _savedSsid = ssid;
    _savedBssid = bssid == _defaultBssid ? '' : bssid;
    await prefs.setString(_lastSsidKey, _savedSsid);
    if (_savedBssid.isEmpty) {
      await prefs.remove(_lastBssidKey);
    } else {
      await prefs.setString(_lastBssidKey, _savedBssid);
    }
  }

  String _normalizeBssid(String? rawBssid) {
    final candidate = (rawBssid ?? '').trim();
    if (candidate.isEmpty) {
      return _defaultBssid;
    }

    final normalized = candidate.toLowerCase();
    final pattern = RegExp(r'^([0-9a-f]{2}:){5}[0-9a-f]{2}$');
    if (!pattern.hasMatch(normalized)) {
      throw const FormatException('BSSID must use aa:bb:cc:dd:ee:ff format');
    }
    return normalized;
  }

  Future<void> _disposeProvisioner() async {
    _timeoutTimer?.cancel();
    _timeoutTimer = null;

    final subscription = _subscription;
    _subscription = null;
    await subscription?.cancel();

    final provisioner = _provisioner;
    _provisioner = null;
    provisioner?.stop();
  }
}
