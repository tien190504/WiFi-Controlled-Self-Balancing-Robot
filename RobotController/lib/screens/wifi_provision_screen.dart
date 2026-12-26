import 'dart:async';

import 'package:flutter/material.dart';

import '../services/wifi_provisioning_service.dart';
import '../theme/app_theme.dart';

class WifiProvisionScreen extends StatefulWidget {
  const WifiProvisionScreen({super.key});

  @override
  State<WifiProvisionScreen> createState() => _WifiProvisionScreenState();
}

class _WifiProvisionScreenState extends State<WifiProvisionScreen> {
  final _provisioning = WifiProvisioningService();
  final _ssidController = TextEditingController();
  final _passwordController = TextEditingController();
  final _bssidController = TextEditingController();
  bool _loadingDraft = true;
  bool _obscurePassword = true;
  bool _reportedSuccess = false;

  @override
  void initState() {
    super.initState();
    unawaited(_loadDraft());
  }

  Future<void> _loadDraft() async {
    _provisioning.resetStatus();
    await _provisioning.loadSavedNetwork();
    _ssidController.text = _provisioning.savedSsid;
    _bssidController.text = _provisioning.savedBssid;
    if (!mounted) {
      return;
    }
    setState(() {
      _loadingDraft = false;
    });
  }

  Future<void> _startProvisioning() async {
    FocusScope.of(context).unfocus();
    _reportedSuccess = false;
    try {
      await _provisioning.start(
        ssid: _ssidController.text,
        password: _passwordController.text,
        bssid: _bssidController.text,
      );
      if (!mounted) {
        return;
      }
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: const Text('SmartConfig is broadcasting to the ESP32.'),
          backgroundColor: AppColors.secondaryAccent,
        ),
      );
    } catch (error) {
      if (!mounted) {
        return;
      }
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(error.toString().replaceAll('FormatException: ', '')),
          backgroundColor: AppColors.danger,
        ),
      );
    }
  }

  Future<void> _stopProvisioning() async {
    await _provisioning.stop();
  }

  void _close([bool provisioned = false]) {
    Navigator.of(context).pop(provisioned);
  }

  Widget _buildGuideCard() {
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: AppColors.primaryAccentDim),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('Provision Wi-Fi', style: AppTextStyles.title()),
          const SizedBox(height: 10),
          Text(
            'Use this when the robot cannot join the phone hotspot or home Wi-Fi yet.',
            style: AppTextStyles.dataValue(),
          ),
          const SizedBox(height: 18),
          _buildStep('1', 'Connect the phone to the target 2.4 GHz Wi-Fi.'),
          _buildStep(
            '2',
            'Power on the robot and wait for it to enter SmartConfig mode.',
          ),
          _buildStep(
            '3',
            'Enter the same SSID and password below, then tap PROVISION.',
          ),
          _buildStep(
            '4',
            'Wait for success, then return and refresh telemetry/device status.',
          ),
          const SizedBox(height: 18),
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: AppColors.backgroundDark,
              borderRadius: BorderRadius.circular(14),
            ),
            child: Text(
              'Tip: leave BSSID empty unless you want to lock provisioning to a specific access point.',
              style: AppTextStyles.caption(),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildStep(String index, String text) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 28,
            height: 28,
            alignment: Alignment.center,
            decoration: BoxDecoration(
              color: AppColors.secondaryAccent,
              borderRadius: BorderRadius.circular(10),
            ),
            child: Text(index, style: AppTextStyles.buttonLabel()),
          ),
          const SizedBox(width: 10),
          Expanded(child: Text(text, style: AppTextStyles.dataValue())),
        ],
      ),
    );
  }

  Widget _buildFormCard() {
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: AppColors.gridDivider),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('Wi-Fi Details', style: AppTextStyles.title()),
          const SizedBox(height: 16),
          TextField(
            controller: _ssidController,
            textInputAction: TextInputAction.next,
            decoration: const InputDecoration(
              labelText: 'SSID',
              hintText: 'Phone hotspot or Wi-Fi name',
            ),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _passwordController,
            obscureText: _obscurePassword,
            textInputAction: TextInputAction.next,
            decoration: InputDecoration(
              labelText: 'Password',
              hintText: 'Leave blank for open network',
              suffixIcon: IconButton(
                onPressed: () {
                  setState(() {
                    _obscurePassword = !_obscurePassword;
                  });
                },
                icon: Icon(
                  _obscurePassword ? Icons.visibility : Icons.visibility_off,
                ),
              ),
            ),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _bssidController,
            textInputAction: TextInputAction.done,
            onSubmitted: (_) => _startProvisioning(),
            decoration: const InputDecoration(
              labelText: 'BSSID (Optional)',
              hintText: 'aa:bb:cc:dd:ee:ff',
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildStatusCard() {
    return ListenableBuilder(
      listenable: _provisioning,
      builder: (context, _) {
        final response = _provisioning.lastResponse;
        final hasError = _provisioning.lastError != null;
        final accent = response != null
            ? AppColors.success
            : hasError
            ? AppColors.danger
            : _provisioning.isProvisioning
            ? AppColors.secondaryAccent
            : AppColors.primaryAccent;

        if (response != null && !_reportedSuccess) {
          _reportedSuccess = true;
          WidgetsBinding.instance.addPostFrameCallback((_) {
            if (!mounted) {
              return;
            }
            ScaffoldMessenger.of(context).showSnackBar(
              SnackBar(
                content: const Text(
                  'ESP32 received the Wi-Fi credentials successfully.',
                ),
                backgroundColor: AppColors.success,
              ),
            );
          });
        }

        return Container(
          padding: const EdgeInsets.all(18),
          decoration: BoxDecoration(
            color: AppColors.surface,
            borderRadius: BorderRadius.circular(18),
            border: Border.all(color: accent.withValues(alpha: 0.6)),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Icon(
                    response != null
                        ? Icons.check_circle
                        : hasError
                        ? Icons.error
                        : _provisioning.isProvisioning
                        ? Icons.wifi_tethering
                        : Icons.settings_input_antenna,
                    color: accent,
                  ),
                  const SizedBox(width: 10),
                  Text(
                    response != null
                        ? 'Provisioned'
                        : hasError
                        ? 'Needs Attention'
                        : _provisioning.isProvisioning
                        ? 'Broadcasting'
                        : 'Idle',
                    style: AppTextStyles.buttonLabel().copyWith(color: accent),
                  ),
                ],
              ),
              const SizedBox(height: 14),
              Text(
                _provisioning.statusMessage,
                style: AppTextStyles.dataValue(),
              ),
              if (response != null) ...[
                const SizedBox(height: 12),
                Text(
                  'Robot BSSID: ${response.bssidText}',
                  style: AppTextStyles.dataValue(),
                ),
                if (response.ipAddressText != null)
                  Padding(
                    padding: const EdgeInsets.only(top: 6),
                    child: Text(
                      'Robot IP: ${response.ipAddressText}',
                      style: AppTextStyles.dataValue(),
                    ),
                  ),
              ],
              if (hasError) ...[
                const SizedBox(height: 12),
                Text(
                  _provisioning.lastError.toString().replaceAll(
                    'FormatException: ',
                    '',
                  ),
                  style: AppTextStyles.caption().copyWith(
                    color: AppColors.danger,
                  ),
                ),
              ],
            ],
          ),
        );
      },
    );
  }

  Widget _buildActionRow() {
    return ListenableBuilder(
      listenable: _provisioning,
      builder: (context, _) {
        return Row(
          children: [
            Expanded(
              child: ElevatedButton.icon(
                onPressed: _provisioning.isProvisioning
                    ? null
                    : _startProvisioning,
                icon: const Icon(Icons.wifi_tethering),
                label: const Text('PROVISION'),
                style: ElevatedButton.styleFrom(
                  backgroundColor: AppColors.secondaryAccent,
                  padding: const EdgeInsets.symmetric(vertical: 14),
                ),
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: ElevatedButton.icon(
                onPressed: _provisioning.isProvisioning
                    ? _stopProvisioning
                    : _provisioning.hasSuccess
                    ? () => _close(true)
                    : () => _close(false),
                icon: Icon(
                  _provisioning.isProvisioning ? Icons.stop : Icons.arrow_back,
                ),
                label: Text(
                  _provisioning.isProvisioning
                      ? 'STOP'
                      : _provisioning.hasSuccess
                      ? 'DONE'
                      : 'BACK',
                ),
                style: ElevatedButton.styleFrom(
                  backgroundColor: _provisioning.isProvisioning
                      ? AppColors.danger
                      : AppColors.gridDivider,
                  padding: const EdgeInsets.symmetric(vertical: 14),
                ),
              ),
            ),
          ],
        );
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Provision Wi-Fi')),
      body: _loadingDraft
          ? const Center(child: CircularProgressIndicator())
          : SafeArea(
              child: LayoutBuilder(
                builder: (context, constraints) {
                  final stackCards =
                      constraints.maxHeight < 620 || constraints.maxWidth < 960;

                  return SingleChildScrollView(
                    padding: const EdgeInsets.all(16),
                    child: stackCards
                        ? Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              _buildGuideCard(),
                              const SizedBox(height: 16),
                              _buildFormCard(),
                              const SizedBox(height: 16),
                              _buildStatusCard(),
                              const SizedBox(height: 16),
                              _buildActionRow(),
                            ],
                          )
                        : Row(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Expanded(flex: 11, child: _buildGuideCard()),
                              const SizedBox(width: 16),
                              Expanded(
                                flex: 12,
                                child: Column(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    _buildFormCard(),
                                    const SizedBox(height: 16),
                                    _buildStatusCard(),
                                    const SizedBox(height: 16),
                                    _buildActionRow(),
                                  ],
                                ),
                              ),
                            ],
                          ),
                  );
                },
              ),
            ),
    );
  }

  @override
  void dispose() {
    unawaited(_provisioning.stop(silent: true));
    _ssidController.dispose();
    _passwordController.dispose();
    _bssidController.dispose();
    super.dispose();
  }
}
