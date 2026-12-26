import 'package:flutter/material.dart';
import '../services/api_service.dart';
import '../services/mqtt_service.dart';
import 'login_screen.dart';
import 'main_screen.dart';
import 'wifi_provision_screen.dart';

class DeviceSelectionScreen extends StatefulWidget {
  const DeviceSelectionScreen({super.key});

  @override
  State<DeviceSelectionScreen> createState() => _DeviceSelectionScreenState();
}

class _DeviceSelectionScreenState extends State<DeviceSelectionScreen> {
  final _api = ApiService();
  final _deviceIdController = TextEditingController();
  final _deviceNameController = TextEditingController();

  List<dynamic> _devices = [];
  bool _isLoading = true;

  @override
  void initState() {
    super.initState();
    _fetchDevices();
  }

  Future<void> _fetchDevices() async {
    setState(() => _isLoading = true);
    final devices = await _api.getDevices();
    setState(() {
      _devices = devices;
      _isLoading = false;
    });
  }

  Future<void> _submitAddDevice(BuildContext dialogContext) async {
    FocusScope.of(dialogContext).unfocus();
    final navigator = Navigator.of(dialogContext);
    final messenger = ScaffoldMessenger.of(context);

    final success = await _api.registerDevice(
      _deviceIdController.text.trim(),
      _deviceNameController.text.trim(),
    );
    if (!mounted) return;

    navigator.pop();
    if (success) {
      _fetchDevices();
    } else {
      messenger.showSnackBar(
        const SnackBar(content: Text('Failed to add device')),
      );
    }
  }

  void _showAddDeviceDialog() {
    _deviceIdController.clear();
    _deviceNameController.clear();

    showDialog(
      context: context,
      builder: (dialogContext) {
        final bottomInset = MediaQuery.of(dialogContext).viewInsets.bottom;
        return AnimatedPadding(
          duration: const Duration(milliseconds: 180),
          curve: Curves.easeOut,
          padding: EdgeInsets.fromLTRB(24, 24, 24, 24 + bottomInset),
          child: AlertDialog(
            scrollable: true,
            insetPadding: const EdgeInsets.symmetric(
              horizontal: 24,
              vertical: 16,
            ),
            title: const Text('Add New Device'),
            content: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  TextField(
                    controller: _deviceIdController,
                    textInputAction: TextInputAction.next,
                    decoration: const InputDecoration(
                      labelText: 'Device ID (e.g., ROBOT_01)',
                    ),
                  ),
                  const SizedBox(height: 12),
                  TextField(
                    controller: _deviceNameController,
                    textInputAction: TextInputAction.done,
                    onSubmitted: (_) => _submitAddDevice(dialogContext),
                    decoration: const InputDecoration(
                      labelText: 'Device Name (e.g., Balance Bot 1)',
                    ),
                  ),
                ],
              ),
            ),
            actions: [
              TextButton(
                onPressed: () => Navigator.pop(dialogContext),
                child: const Text('Cancel'),
              ),
              ElevatedButton(
                onPressed: () => _submitAddDevice(dialogContext),
                child: const Text('Add'),
              ),
            ],
          ),
        );
      },
    );
  }

  void _selectDevice(String deviceId) {
    // 1. Give deviceId to MQTT Service
    final mqtt = MqttService();
    mqtt.setDeviceId(deviceId);

    // 2. Navigate to MainScreen
    Navigator.of(
      context,
    ).pushReplacement(MaterialPageRoute(builder: (_) => const MainScreen()));
  }

  void _logout() async {
    await _api.logout();
    if (mounted) {
      Navigator.of(
        context,
      ).pushReplacement(MaterialPageRoute(builder: (_) => const LoginScreen()));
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
          'Wi-Fi sent to ESP32. Refreshing device presence in a few seconds...',
        ),
        backgroundColor: Colors.green,
      ),
    );

    await Future<void>.delayed(const Duration(seconds: 4));
    if (!mounted) {
      return;
    }
    await _fetchDevices();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Select a Robot'),
        actions: [
          IconButton(
            icon: const Icon(Icons.wifi_tethering),
            tooltip: 'Provision Wi-Fi',
            onPressed: _openProvisionScreen,
          ),
          IconButton(icon: const Icon(Icons.refresh), onPressed: _fetchDevices),
          IconButton(icon: const Icon(Icons.logout), onPressed: _logout),
        ],
      ),
      floatingActionButton: FloatingActionButton(
        onPressed: _showAddDeviceDialog,
        child: const Icon(Icons.add),
      ),
      body: _isLoading
          ? const Center(child: CircularProgressIndicator())
          : _devices.isEmpty
          ? const Center(child: Text('No devices found. Add one!'))
          : ListView.builder(
              itemCount: _devices.length,
              itemBuilder: (context, index) {
                final device = _devices[index];
                final isOnline = device['connected'] == true;
                final wifiConnected = device['wifiConnected'] == true;
                final mqttConnected = device['mqttConnected'] == true;
                final statusLine = isOnline ? 'Robot online' : 'Robot offline';
                final transportLine = isOnline
                    ? 'Wi-Fi OK | MQTT OK'
                    : [
                        if (wifiConnected) 'Wi-Fi OK' else 'Wi-Fi down',
                        if (mqttConnected) 'MQTT OK' else 'MQTT down',
                      ].join(' | ');
                return ListTile(
                  isThreeLine: true,
                  leading: Icon(
                    Icons.smart_toy,
                    color: isOnline ? Colors.green : Colors.grey,
                    size: 32,
                  ),
                  title: Text(device['name'] ?? device['deviceId']),
                  subtitle: Text(
                    'ID: ${device['deviceId']}\n$statusLine | $transportLine',
                  ),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () => _selectDevice(device['deviceId']),
                );
              },
            ),
    );
  }

  @override
  void dispose() {
    _deviceIdController.dispose();
    _deviceNameController.dispose();
    super.dispose();
  }
}
