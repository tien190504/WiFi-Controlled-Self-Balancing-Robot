import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../services/api_service.dart';
import '../services/mqtt_service.dart';
import '../theme/app_theme.dart';
import '../widgets/hexagon_button.dart';
import 'button_screen.dart';
import 'device_selection_screen.dart';
import 'gravity_screen.dart';
import 'login_screen.dart';
import 'pid_screen.dart';
import 'rocker_screen.dart';
import 'wifi_provision_screen.dart';
import 'waveform_screen.dart';

enum ControlMode { rocker, button, gravity, pid, waveform }

class MainScreen extends StatefulWidget {
  const MainScreen({super.key});

  @override
  State<MainScreen> createState() => _MainScreenState();
}

class _MainScreenState extends State<MainScreen> {
  ControlMode _currentMode = ControlMode.rocker;
  final _api = ApiService();

  static const _modeLabels = {
    ControlMode.rocker: 'ROCKER',
    ControlMode.button: 'BUTTON',
    ControlMode.gravity: 'GRAVITY',
    ControlMode.pid: 'PID',
    ControlMode.waveform: 'WAVE',
  };

  @override
  void initState() {
    super.initState();
    unawaited(_ensureTelemetryConnection());
  }

  void _switchMode(ControlMode mode) {
    if (mode == _currentMode) return;
    HapticFeedback.lightImpact();
    setState(() => _currentMode = mode);
  }

  void _goBack() {
    Navigator.of(context).pushReplacement(
      MaterialPageRoute(builder: (_) => const DeviceSelectionScreen()),
    );
  }

  Future<void> _logout() async {
    await _api.logout();
    if (mounted) {
      Navigator.of(
        context,
      ).pushReplacement(MaterialPageRoute(builder: (_) => const LoginScreen()));
    }
  }

  Future<void> _ensureTelemetryConnection({bool forceRefresh = false}) async {
    final mqtt = MqttService();
    final discovered = await _api.discoverBackend(forceRefresh: forceRefresh);
    if (!discovered || _api.serverHost == null) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            _api.lastError ?? 'robot_backend is not reachable on this network',
          ),
          backgroundColor: AppColors.danger,
        ),
      );
      return;
    }

    await mqtt.updateDiscoveredConfig(
      _api.serverHost!,
      nextPort: _api.mqttPort,
    );

    if (forceRefresh && mqtt.isConnected) {
      mqtt.disconnect();
    }

    if (mqtt.isConnected || mqtt.isConnecting) {
      return;
    }

    final error = await mqtt.connect();
    if (!mounted) return;

    if (error != null) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(error), backgroundColor: AppColors.danger),
      );
    } else if (forceRefresh) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            'Telemetry connected to ${mqtt.brokerUrl}:${mqtt.port}',
          ),
          backgroundColor: AppColors.success.withValues(alpha: 0.8),
        ),
      );
    }
  }

  Future<void> _openProvisionScreen() async {
    final provisioned = await Navigator.of(context).push<bool>(
      MaterialPageRoute(builder: (_) => const WifiProvisionScreen()),
    );

    if (!mounted || provisioned != true) {
      return;
    }

    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: const Text(
          'ESP32 received Wi-Fi credentials. Rechecking telemetry shortly...',
        ),
        backgroundColor: AppColors.success,
      ),
    );

    await Future<void>.delayed(const Duration(seconds: 4));
    if (!mounted) {
      return;
    }
    await _ensureTelemetryConnection(forceRefresh: true);
  }

  Widget _buildScreen() {
    switch (_currentMode) {
      case ControlMode.rocker:
        return const RockerScreen();
      case ControlMode.button:
        return const ButtonScreen();
      case ControlMode.gravity:
        return const GravityScreen();
      case ControlMode.pid:
        return const PidScreen();
      case ControlMode.waveform:
        return const WaveformScreen();
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      resizeToAvoidBottomInset: false,
      body: SafeArea(
        child: Row(
          children: [
            Expanded(
              flex: 83,
              child: AnimatedSwitcher(
                duration: const Duration(milliseconds: 250),
                child: KeyedSubtree(
                  key: ValueKey(_currentMode),
                  child: _buildScreen(),
                ),
              ),
            ),
            Container(width: 1, color: AppColors.gridDivider),
            SizedBox(
              width: MediaQuery.of(context).size.width * 0.17,
              child: Container(
                color: AppColors.backgroundDark,
                child: LayoutBuilder(
                  builder: (context, constraints) {
                    final navHeight = constraints.maxHeight < 560 ? 52.0 : 66.0;
                    return SingleChildScrollView(
                      padding: const EdgeInsets.fromLTRB(8, 8, 8, 12),
                      child: ConstrainedBox(
                        constraints: BoxConstraints(
                          minHeight: constraints.maxHeight - 20,
                        ),
                        child: Column(
                          children: [
                            ...ControlMode.values.map(
                              (mode) => Padding(
                                padding: const EdgeInsets.symmetric(
                                  vertical: 4,
                                ),
                                child: SizedBox(
                                  width: double.infinity,
                                  height: navHeight,
                                  child: HexagonButton(
                                    label: _modeLabels[mode]!,
                                    isActive: _currentMode == mode,
                                    onTap: () => _switchMode(mode),
                                  ),
                                ),
                              ),
                            ),
                            const SizedBox(height: 12),
                            SizedBox(
                              width: double.infinity,
                              height: 42,
                              child: ElevatedButton(
                                onPressed: _openProvisionScreen,
                                style: ElevatedButton.styleFrom(
                                  backgroundColor: AppColors.primaryAccent,
                                  foregroundColor: AppColors.background,
                                ),
                                child: const Text(
                                  'PROVISION',
                                  style: TextStyle(fontSize: 11),
                                ),
                              ),
                            ),
                            const SizedBox(height: 10),
                            ListenableBuilder(
                              listenable: MqttService(),
                              builder: (context, _) {
                                final mqtt = MqttService();
                                return SizedBox(
                                  width: double.infinity,
                                  height: 42,
                                  child: ElevatedButton(
                                    onPressed: mqtt.isConnecting
                                        ? null
                                        : () {
                                            if (mqtt.isConnected) {
                                              mqtt.disconnect();
                                            } else {
                                              unawaited(
                                                _ensureTelemetryConnection(
                                                  forceRefresh: true,
                                                ),
                                              );
                                            }
                                          },
                                    style: ElevatedButton.styleFrom(
                                      backgroundColor: mqtt.isConnected
                                          ? AppColors.danger
                                          : mqtt.isConnecting
                                          ? AppColors.gridDivider
                                          : AppColors.secondaryAccent,
                                    ),
                                    child: Text(
                                      mqtt.isConnected
                                          ? 'DISCONNECT'
                                          : mqtt.isConnecting
                                          ? 'SYNCING...'
                                          : 'SYNC TELEMETRY',
                                      style: const TextStyle(fontSize: 11),
                                    ),
                                  ),
                                );
                              },
                            ),
                            const SizedBox(height: 10),
                            SizedBox(
                              width: double.infinity,
                              height: 42,
                              child: ElevatedButton(
                                onPressed: _goBack,
                                style: ElevatedButton.styleFrom(
                                  backgroundColor: AppColors.secondaryAccent,
                                ),
                                child: const Text(
                                  'EXIT',
                                  style: TextStyle(fontSize: 11),
                                ),
                              ),
                            ),
                            const SizedBox(height: 8),
                            SizedBox(
                              width: double.infinity,
                              height: 42,
                              child: ElevatedButton(
                                onPressed: _logout,
                                style: ElevatedButton.styleFrom(
                                  backgroundColor: AppColors.danger,
                                ),
                                child: const Text(
                                  'LOGOUT',
                                  style: TextStyle(fontSize: 11),
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    );
                  },
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
