import 'dart:async';

import 'package:flutter/material.dart';

import '../services/api_service.dart';
import 'device_selection_screen.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _usernameController = TextEditingController();
  final _passwordController = TextEditingController();
  final _emailController = TextEditingController();
  final _api = ApiService();

  bool _isLoading = false;
  bool _isLoginMode = true;

  @override
  void initState() {
    super.initState();
    _api.addListener(_handleApiChanged);
    if (!_api.hasDiscoveredServer && !_api.isDiscovering) {
      unawaited(_api.discoverBackend(forceRefresh: true));
    }
  }

  Future<void> _refreshDiscovery() async {
    await _api.discoverBackend(forceRefresh: true);
  }

  Future<void> _submit() async {
    setState(() {
      _isLoading = true;
    });

    final success = _isLoginMode
        ? await _api.login(
            _usernameController.text.trim(),
            _passwordController.text.trim(),
          )
        : await _api.registerUser(
            _emailController.text.trim(),
            _usernameController.text.trim(),
            _passwordController.text.trim(),
          );

    if (!mounted) return;

    setState(() {
      _isLoading = false;
    });

    if (success) {
      Navigator.of(context).pushReplacement(
        MaterialPageRoute(builder: (_) => const DeviceSelectionScreen()),
      );
      return;
    }

    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          _api.lastError ??
              (_isLoginMode ? 'Login failed' : 'Registration failed'),
        ),
      ),
    );
  }

  void _handleApiChanged() {
    if (mounted) {
      setState(() {});
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(_isLoginMode ? 'Login' : 'Register')),
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 420),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const Icon(
                  Icons.smart_toy,
                  size: 80,
                  color: Colors.blueAccent,
                ),
                const SizedBox(height: 32),
                if (!_isLoginMode) ...[
                  TextField(
                    controller: _emailController,
                    decoration: const InputDecoration(
                      labelText: 'Email',
                      border: OutlineInputBorder(),
                    ),
                    keyboardType: TextInputType.emailAddress,
                  ),
                  const SizedBox(height: 16),
                ],
                TextField(
                  controller: _usernameController,
                  decoration: const InputDecoration(
                    labelText: 'Username',
                    border: OutlineInputBorder(),
                  ),
                ),
                const SizedBox(height: 16),
                TextField(
                  controller: _passwordController,
                  decoration: const InputDecoration(
                    labelText: 'Password',
                    border: OutlineInputBorder(),
                  ),
                  obscureText: true,
                ),
                const SizedBox(height: 16),
                Container(
                  padding: const EdgeInsets.all(16),
                  decoration: BoxDecoration(
                    border: Border.all(color: Colors.blueGrey.shade200),
                    borderRadius: BorderRadius.circular(12),
                    color: Colors.blueGrey.shade50,
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          const Icon(Icons.wifi_tethering),
                          const SizedBox(width: 8),
                          Expanded(
                            child: Text(
                              'robot_backend discovery',
                              overflow: TextOverflow.ellipsis,
                              style: Theme.of(context).textTheme.titleMedium,
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 12),
                      Text(
                        _api.isDiscovering
                            ? 'Searching for robot_backend on your current network...'
                            : _api.hasDiscoveredServer
                            ? 'Discovered server: ${_api.discoveredEndpointLabel}\nMQTT port: ${_api.mqttPort}'
                            : 'robot_backend has not been found yet. Keep the phone and server on the same Wi-Fi, then rescan.',
                      ),
                      const SizedBox(height: 12),
                      OutlinedButton.icon(
                        onPressed: _api.isDiscovering ? null : _refreshDiscovery,
                        icon: const Icon(Icons.radar),
                        label: Text(
                          _api.isDiscovering ? 'Searching...' : 'Rescan Network',
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 24),
                ElevatedButton(
                  onPressed: _isLoading || _api.isDiscovering ? null : _submit,
                  style: ElevatedButton.styleFrom(
                    padding: const EdgeInsets.symmetric(vertical: 16),
                  ),
                  child: _isLoading
                      ? const CircularProgressIndicator()
                      : Text(_isLoginMode ? 'Login' : 'Register'),
                ),
                const SizedBox(height: 16),
                TextButton(
                  onPressed: () {
                    setState(() {
                      _isLoginMode = !_isLoginMode;
                    });
                  },
                  child: Text(
                    _isLoginMode
                        ? 'Do not have an account? Register'
                        : 'Already have an account? Login',
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  @override
  void dispose() {
    _api.removeListener(_handleApiChanged);
    _usernameController.dispose();
    _passwordController.dispose();
    _emailController.dispose();
    super.dispose();
  }
}
