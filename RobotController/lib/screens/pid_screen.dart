import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../theme/app_theme.dart';
import '../services/api_service.dart';
import '../services/mqtt_service.dart';
import '../services/pid_storage_service.dart';

/// PID Adjustment screen with Angle and Speed PID panels.
class PidScreen extends StatefulWidget {
  const PidScreen({super.key});

  @override
  State<PidScreen> createState() => _PidScreenState();
}

class _PidScreenState extends State<PidScreen> with WidgetsBindingObserver {
  static const double _pidPMax = 1000.0;
  static const double _pidIMax = 1000.0;
  static const double _pidDMax = 1000.0;

  final _api = ApiService();
  final _storage = PidStorageService();

  double _angleP = PidValues.defaults.angleP;
  double _angleI = PidValues.defaults.angleI;
  double _angleD = PidValues.defaults.angleD;
  double _speedP = PidValues.defaults.speedP;
  double _speedI = PidValues.defaults.speedI;
  double _speedD = PidValues.defaults.speedD;

  late final TextEditingController _anglePCtrl;
  late final TextEditingController _angleICtrl;
  late final TextEditingController _angleDCtrl;
  late final TextEditingController _speedPCtrl;
  late final TextEditingController _speedICtrl;
  late final TextEditingController _speedDCtrl;
  late final TextEditingController _pidEditorCtrl;
  late final FocusNode _pidEditorFocusNode;

  Timer? _saveDebounce;
  PidValues? _queuedRemoteValues;
  Future<void> _remoteSyncFuture = Future.value();
  bool _remoteSyncRunning = false;
  bool _hasSavedLocalValue = false;
  bool _hasMeaningfulPidState = false;
  bool _isDisposed = false;
  String _syncStatus = '';
  String? _editingPidLabel;
  double _editingPidMax = 0;
  int _editingPidDecimals = 1;
  TextEditingController? _editingPidValueCtrl;
  void Function(double)? _editingPidOnChanged;

  String? get _deviceId => MqttService().deviceId;
  bool get _canSyncRemotely => _deviceId != null && _api.isAuthenticated;
  bool get _isPidEditorOpen =>
      _editingPidValueCtrl != null && _editingPidOnChanged != null;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _anglePCtrl = TextEditingController(text: _formatValue(_angleP));
    _angleICtrl = TextEditingController(text: _formatIValue(_angleI));
    _angleDCtrl = TextEditingController(text: _formatDValue(_angleD));
    _speedPCtrl = TextEditingController(text: _formatValue(_speedP));
    _speedICtrl = TextEditingController(text: _formatIValue(_speedI));
    _speedDCtrl = TextEditingController(text: _formatDValue(_speedD));
    _pidEditorCtrl = TextEditingController();
    _pidEditorFocusNode = FocusNode();
    unawaited(_initializePidValues());
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state != AppLifecycleState.resumed) {
      _saveDebounce?.cancel();
      unawaited(_flushPendingChanges());
    }
  }

  @override
  void dispose() {
    _isDisposed = true;
    WidgetsBinding.instance.removeObserver(this);
    _saveDebounce?.cancel();
    unawaited(_flushPendingChanges());
    _anglePCtrl.dispose();
    _angleICtrl.dispose();
    _angleDCtrl.dispose();
    _speedPCtrl.dispose();
    _speedICtrl.dispose();
    _speedDCtrl.dispose();
    _pidEditorCtrl.dispose();
    _pidEditorFocusNode.dispose();
    super.dispose();
  }

  Future<void> _initializePidValues() async {
    PidValues? localValues;
    _hasSavedLocalValue = await _storage.hasSavedValuesForDevice(_deviceId);
    _hasMeaningfulPidState = _hasSavedLocalValue;

    if (_hasSavedLocalValue) {
      localValues = await _storage.loadForDevice(_deviceId);
      if (_isDisposed || !mounted) return;
      setState(() {
        _applyValues(localValues!);
      });
    }

    if (!_canSyncRemotely) {
      if (_hasSavedLocalValue) {
        _setSyncStatus('Saved locally / backend unavailable');
      }
      return;
    }

    final remoteValues = await _api.getDevicePid(_deviceId!);
    if (_isDisposed || !mounted) return;

    if (remoteValues != null) {
      await _storeLocal(remoteValues);
      _hasMeaningfulPidState = true;
      if (_isDisposed || !mounted) return;
      setState(() {
        _applyValues(remoteValues);
        _syncStatus = 'Saved';
      });
      return;
    }

    if (_api.lastError != null) {
      if (_hasSavedLocalValue) {
        _setSyncStatus('Saved locally / backend unavailable');
      }
      return;
    }

    if (_hasSavedLocalValue && localValues != null) {
      await _persistSnapshot(localValues);
    }
  }

  Future<void> _storeLocal(PidValues values) async {
    await _storage.saveForDevice(_deviceId, values);
    _hasSavedLocalValue = true;
  }

  Future<void> _persistSnapshot(
    PidValues snapshot, {
    bool force = false,
  }) async {
    if (force) {
      _hasMeaningfulPidState = true;
    }
    if (!force && !_hasMeaningfulPidState) {
      return;
    }

    await _storeLocal(snapshot);

    if (!_canSyncRemotely) {
      _setSyncStatus('Saved locally / backend unavailable');
      return;
    }

    await _queueRemoteSync(snapshot);
  }

  Future<void> _queueRemoteSync(PidValues values) {
    _queuedRemoteValues = values;
    if (_remoteSyncRunning) {
      return _remoteSyncFuture;
    }

    _remoteSyncFuture = _runRemoteSyncLoop();
    return _remoteSyncFuture;
  }

  Future<void> _runRemoteSyncLoop() async {
    _remoteSyncRunning = true;
    try {
      while (_queuedRemoteValues != null) {
        final snapshot = _queuedRemoteValues!;
        _queuedRemoteValues = null;
        _setSyncStatus('Syncing...');

        final success = await _api.saveDevicePid(_deviceId!, snapshot);
        if (success) {
          _setSyncStatus('Saved');
        } else {
          _setSyncStatus('Saved locally / backend unavailable');
        }
      }
    } finally {
      _remoteSyncRunning = false;
    }
  }

  Future<void> _flushPendingChanges({bool force = false}) async {
    _saveDebounce?.cancel();
    await _persistSnapshot(_currentValues, force: force);
    await _remoteSyncFuture;
  }

  void _schedulePersist() {
    final snapshot = _currentValues;
    _saveDebounce?.cancel();
    _saveDebounce = Timer(const Duration(milliseconds: 400), () {
      unawaited(_persistSnapshot(snapshot));
    });
  }

  void _applyValues(PidValues values) {
    _angleP = values.angleP;
    _angleI = values.angleI;
    _angleD = values.angleD;
    _speedP = values.speedP;
    _speedI = values.speedI;
    _speedD = values.speedD;
    _syncControllers();
  }

  void _syncControllers() {
    _anglePCtrl.text = _formatValue(_angleP);
    _angleICtrl.text = _formatIValue(_angleI);
    _angleDCtrl.text = _formatDValue(_angleD);
    _speedPCtrl.text = _formatValue(_speedP);
    _speedICtrl.text = _formatIValue(_speedI);
    _speedDCtrl.text = _formatDValue(_speedD);
  }

  void _updatePidValue(VoidCallback update) {
    _hasMeaningfulPidState = true;
    setState(update);
    _schedulePersist();
  }

  PidValues get _currentValues => PidValues(
    angleP: _angleP,
    angleI: _angleI,
    angleD: _angleD,
    speedP: _speedP,
    speedI: _speedI,
    speedD: _speedD,
  );

  String _formatValue(double value) => value.toStringAsFixed(1);
  String _formatIValue(double value) => value.toStringAsFixed(4);
  String _formatDValue(double value) => value.toStringAsFixed(3);
  String _formatPidValue(double value, int decimals) =>
      value.toStringAsFixed(decimals);

  double _normalizePidValue(double value, int decimals) =>
      double.parse(value.toStringAsFixed(decimals));

  void _setSyncStatus(String status) {
    if (_isDisposed || !mounted || _syncStatus == status) return;
    setState(() {
      _syncStatus = status;
    });
  }

  void _resetDefaults() {
    final defaults = PidValues.defaults;
    _hasMeaningfulPidState = true;
    setState(() {
      _applyValues(defaults);
    });
    unawaited(_persistSnapshot(defaults, force: true));
  }

  void _sendAnglePID() {
    unawaited(_sendAnglePidInternal());
  }

  Future<void> _sendAnglePidInternal() async {
    await _flushPendingChanges(force: true);

    final mqtt = MqttService();
    if (mqtt.deviceId == null) {
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(const SnackBar(content: Text('No device selected')));
      return;
    }

    if (!mqtt.isConnected) {
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(const SnackBar(content: Text('MQTT is not connected')));
      return;
    }

    final published = mqtt.publish(mqtt.topicPidAngle, {
      'P': _angleP,
      'I': _angleI,
      'D': _angleD,
    });
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          published
              ? 'Angle PID sent to device'
              : 'Failed to publish Angle PID',
        ),
        duration: const Duration(seconds: 1),
      ),
    );
  }

  void _sendSpeedPID() {
    unawaited(_sendSpeedPidInternal());
  }

  Future<void> _sendSpeedPidInternal() async {
    await _flushPendingChanges(force: true);

    final mqtt = MqttService();
    if (mqtt.deviceId == null) {
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(const SnackBar(content: Text('No device selected')));
      return;
    }

    if (!mqtt.isConnected) {
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(const SnackBar(content: Text('MQTT is not connected')));
      return;
    }

    final published = mqtt.publish(mqtt.topicPidSpeed, {
      'P': _speedP,
      'I': _speedI,
      'D': _speedD,
    });
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          published
              ? 'Speed PID sent to device'
              : 'Failed to publish Speed PID',
        ),
        duration: const Duration(seconds: 1),
      ),
    );
  }

  Future<void> _sendTrimCommand(
    Map<String, dynamic> payload,
    String successMessage,
  ) async {
    final mqtt = MqttService();
    final deviceId = mqtt.deviceId;

    if (deviceId == null || deviceId.isEmpty) {
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(const SnackBar(content: Text('No device selected')));
      return;
    }

    if (!mqtt.isConnected) {
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(const SnackBar(content: Text('MQTT is not connected')));
      return;
    }

    mqtt.publish(mqtt.topicControlMove, {
      'deviceId': deviceId,
      'mode': 'trim',
      'source': 'mobile_app',
      ...payload,
    });

    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(successMessage),
        duration: const Duration(seconds: 1),
      ),
    );
  }

  void _nudgeTrim(double delta) {
    HapticFeedback.selectionClick();
    unawaited(
      _sendTrimCommand({
        'balanceTrimDelta': delta,
      }, delta < 0 ? 'Trim moved backward' : 'Trim moved forward'),
    );
  }

  void _captureCurrentBalance() {
    HapticFeedback.mediumImpact();
    unawaited(
      _sendTrimCommand({
        'captureBalanceTrim': true,
      }, 'Captured current angle as balance trim'),
    );
  }

  void _resetTrim() {
    HapticFeedback.selectionClick();
    unawaited(
      _sendTrimCommand({'balanceTrim': 0}, 'Balance trim reset to 0.0 deg'),
    );
  }

  Widget _buildTrimButton(
    String label,
    VoidCallback? onPressed, {
    bool primary = false,
  }) {
    final child = Text(label, style: const TextStyle(fontSize: 12));
    return SizedBox(
      height: 38,
      child: primary
          ? ElevatedButton(onPressed: onPressed, child: child)
          : OutlinedButton(
              onPressed: onPressed,
              style: OutlinedButton.styleFrom(
                foregroundColor: AppColors.textPrimary,
                side: const BorderSide(color: AppColors.gridDivider),
              ),
              child: child,
            ),
    );
  }

  Widget _buildBalanceTrimPanel() {
    return ListenableBuilder(
      listenable: MqttService(),
      builder: (context, _) {
        final mqtt = MqttService();
        final canSend =
            mqtt.isConnected &&
            mqtt.deviceId != null &&
            mqtt.deviceId!.isNotEmpty;

        return Padding(
          padding: const EdgeInsets.fromLTRB(16, 0, 16, 8),
          child: Container(
            width: double.infinity,
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
              color: AppColors.surface,
              borderRadius: BorderRadius.circular(8),
            ),
            child: LayoutBuilder(
              builder: (context, constraints) {
                final compact = constraints.maxWidth < 640;
                return Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    if (compact) ...[
                      Text(
                        'BALANCE TRIM',
                        style: AppTextStyles.title().copyWith(fontSize: 16),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        'ANGLE ${mqtt.angle.toStringAsFixed(1)} deg   TRIM ${mqtt.balanceTrim.toStringAsFixed(1)} deg',
                        style: AppTextStyles.caption(),
                      ),
                    ] else
                      Row(
                        children: [
                          Text(
                            'BALANCE TRIM',
                            style: AppTextStyles.title().copyWith(fontSize: 16),
                          ),
                          const Spacer(),
                          Flexible(
                            child: Text(
                              'ANGLE ${mqtt.angle.toStringAsFixed(1)} deg   TRIM ${mqtt.balanceTrim.toStringAsFixed(1)} deg',
                              textAlign: TextAlign.right,
                              style: AppTextStyles.caption(),
                            ),
                          ),
                        ],
                      ),
                    const SizedBox(height: 10),
                    Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: [
                        _buildTrimButton(
                          '-0.2 deg',
                          canSend ? () => _nudgeTrim(-0.2) : null,
                        ),
                        _buildTrimButton(
                          '+0.2 deg',
                          canSend ? () => _nudgeTrim(0.2) : null,
                        ),
                        _buildTrimButton(
                          'CAPTURE CURRENT',
                          canSend ? _captureCurrentBalance : null,
                          primary: true,
                        ),
                        _buildTrimButton(
                          'RESET 0 deg',
                          canSend ? _resetTrim : null,
                        ),
                      ],
                    ),
                    if (!canSend) ...[
                      const SizedBox(height: 8),
                      Text(
                        'Connect MQTT and choose a device to tune trim live.',
                        style: AppTextStyles.caption(),
                      ),
                    ],
                  ],
                );
              },
            ),
          ),
        );
      },
    );
  }

  Widget _buildSliderRow(
    String label,
    double value,
    double max,
    int decimals,
    TextEditingController ctrl,
    void Function(double) onChanged,
  ) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        children: [
          SizedBox(
            width: 20,
            child: Text(
              label,
              style: const TextStyle(
                color: AppColors.textPrimary,
                fontSize: 14,
                fontWeight: FontWeight.bold,
              ),
            ),
          ),
          Expanded(
            child: Slider(
              value: value,
              min: 0,
              max: max,
              onChanged: (v) {
                final normalized = _normalizePidValue(v, decimals);
                onChanged(normalized);
                ctrl.text = _formatPidValue(normalized, decimals);
              },
            ),
          ),
          SizedBox(
            width: 86,
            height: 34,
            child: Material(
              color: AppColors.background,
              borderRadius: BorderRadius.circular(6),
              child: InkWell(
                borderRadius: BorderRadius.circular(6),
                onTap: () => _openPidValueEditor(
                  label: label,
                  max: max,
                  decimals: decimals,
                  controller: ctrl,
                  onChanged: onChanged,
                ),
                child: Center(
                  child: Text(
                    ctrl.text,
                    style: const TextStyle(
                      color: AppColors.textPrimary,
                      fontSize: 13,
                    ),
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

  void _openPidValueEditor({
    required String label,
    required double max,
    required int decimals,
    required TextEditingController controller,
    required void Function(double) onChanged,
  }) {
    setState(() {
      _editingPidLabel = label;
      _editingPidMax = max;
      _editingPidDecimals = decimals;
      _editingPidValueCtrl = controller;
      _editingPidOnChanged = onChanged;
      _pidEditorCtrl.text = controller.text;
      _pidEditorCtrl.selection = TextSelection(
        baseOffset: 0,
        extentOffset: _pidEditorCtrl.text.length,
      );
    });

    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      _pidEditorFocusNode.requestFocus();
    });
  }

  void _closePidValueEditor() {
    _pidEditorFocusNode.unfocus();
    if (!mounted) return;
    setState(() {
      _editingPidLabel = null;
      _editingPidMax = 0;
      _editingPidDecimals = 1;
      _editingPidValueCtrl = null;
      _editingPidOnChanged = null;
      _pidEditorCtrl.clear();
    });
  }

  void _applyPidManualValue() {
    if (!_isPidEditorOpen) {
      return;
    }

    final rawValue = _pidEditorCtrl.text.trim();
    final parsed = double.tryParse(rawValue);
    if (parsed == null) {
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(const SnackBar(content: Text('Gia tri PID khong hop le')));
      return;
    }

    final clamped = _normalizePidValue(
      parsed.clamp(0, _editingPidMax).toDouble(),
      _editingPidDecimals,
    );
    _editingPidOnChanged?.call(clamped);
    _editingPidValueCtrl?.text = _formatPidValue(clamped, _editingPidDecimals);
    _closePidValueEditor();
  }

  Widget _buildPidEditorOverlay() {
    final bottomInset = MediaQuery.viewInsetsOf(context).bottom;

    return AnimatedPositioned(
      duration: const Duration(milliseconds: 200),
      curve: Curves.easeOut,
      left: 16,
      right: 16,
      bottom: (_isPidEditorOpen ? 16 : -260) + bottomInset,
      child: IgnorePointer(
        ignoring: !_isPidEditorOpen,
        child: AnimatedOpacity(
          duration: const Duration(milliseconds: 150),
          opacity: _isPidEditorOpen ? 1 : 0,
          child: Material(
            color: AppColors.surface,
            borderRadius: BorderRadius.circular(16),
            elevation: 16,
            child: Padding(
              padding: const EdgeInsets.all(18),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Nhap gia tri ${_editingPidLabel ?? ''}',
                    style: AppTextStyles.title().copyWith(fontSize: 16),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    'Gia tri hop le: ${_formatPidValue(0.0, _editingPidDecimals)} - ${_formatPidValue(_editingPidMax, _editingPidDecimals)}',
                    style: AppTextStyles.caption(),
                  ),
                  const SizedBox(height: 12),
                  TextField(
                    controller: _pidEditorCtrl,
                    focusNode: _pidEditorFocusNode,
                    textAlign: TextAlign.center,
                    keyboardType: const TextInputType.numberWithOptions(
                      decimal: true,
                    ),
                    inputFormatters: [
                      FilteringTextInputFormatter.allow(RegExp(r'[\d.]')),
                    ],
                    style: const TextStyle(
                      color: AppColors.textPrimary,
                      fontSize: 26,
                      fontWeight: FontWeight.w600,
                    ),
                    decoration: InputDecoration(
                      hintText: _formatPidValue(0.0, _editingPidDecimals),
                    ),
                    onSubmitted: (_) => _applyPidManualValue(),
                  ),
                  const SizedBox(height: 14),
                  Row(
                    children: [
                      Expanded(
                        child: OutlinedButton(
                          onPressed: _closePidValueEditor,
                          style: OutlinedButton.styleFrom(
                            foregroundColor: AppColors.textPrimary,
                            side: const BorderSide(
                              color: AppColors.gridDivider,
                            ),
                          ),
                          child: const Text('Huy'),
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: ElevatedButton(
                          onPressed: _applyPidManualValue,
                          child: const Text('Luu'),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildPIDPanel(
    String title,
    double p,
    double i,
    double d,
    TextEditingController pCtrl,
    TextEditingController iCtrl,
    TextEditingController dCtrl,
    void Function(double) onP,
    void Function(double) onI,
    void Function(double) onD,
    VoidCallback onSend,
  ) {
    return Container(
      margin: const EdgeInsets.all(6),
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(8),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(title, style: AppTextStyles.title().copyWith(fontSize: 16)),
          const SizedBox(height: 8),
          Column(
            children: [
              _buildSliderRow('P', p, _pidPMax, 1, pCtrl, onP),
              _buildSliderRow('I', i, _pidIMax, 4, iCtrl, onI),
              _buildSliderRow('D', d, _pidDMax, 3, dCtrl, onD),
            ],
          ),
          const SizedBox(height: 12),
          SizedBox(
            width: double.infinity,
            height: 38,
            child: ElevatedButton(
              onPressed: onSend,
              child: const Text('SEND', style: TextStyle(fontSize: 14)),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildSyncBadge() {
    if (_syncStatus.isEmpty) {
      return const SizedBox.shrink();
    }

    final bool isSaved = _syncStatus == 'Saved';
    final bool isSyncing = _syncStatus == 'Syncing...';
    final Color borderColor = isSaved
        ? AppColors.success
        : isSyncing
        ? AppColors.secondaryAccent
        : AppColors.danger;

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        border: Border.all(color: borderColor),
        borderRadius: BorderRadius.circular(999),
        color: AppColors.background,
      ),
      child: Text(
        _syncStatus,
        style: TextStyle(
          color: borderColor,
          fontSize: 11,
          fontWeight: FontWeight.w600,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        final compact = constraints.maxHeight < 520 || constraints.maxWidth < 860;

        return Stack(
          children: [
            SingleChildScrollView(
              padding: const EdgeInsets.only(bottom: 24),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Padding(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 16,
                      vertical: 8,
                    ),
                    child: compact
                        ? Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Wrap(
                                spacing: 12,
                                runSpacing: 8,
                                crossAxisAlignment: WrapCrossAlignment.center,
                                children: [
                                  Text('PID TUNING', style: AppTextStyles.title()),
                                  _buildSyncBadge(),
                                ],
                              ),
                              const SizedBox(height: 8),
                              OutlinedButton(
                                onPressed: _resetDefaults,
                                style: OutlinedButton.styleFrom(
                                  foregroundColor: AppColors.textSecondary,
                                  side: const BorderSide(
                                    color: AppColors.gridDivider,
                                  ),
                                ),
                                child: const Text(
                                  'RESET DEFAULT',
                                  style: TextStyle(fontSize: 11),
                                ),
                              ),
                            ],
                          )
                        : Row(
                            children: [
                              Text('PID TUNING', style: AppTextStyles.title()),
                              const SizedBox(width: 12),
                              _buildSyncBadge(),
                              const Spacer(),
                              OutlinedButton(
                                onPressed: _resetDefaults,
                                style: OutlinedButton.styleFrom(
                                  foregroundColor: AppColors.textSecondary,
                                  side: const BorderSide(
                                    color: AppColors.gridDivider,
                                  ),
                                ),
                                child: const Text(
                                  'RESET DEFAULT',
                                  style: TextStyle(fontSize: 11),
                                ),
                              ),
                            ],
                          ),
                  ),
                  _buildBalanceTrimPanel(),
                  Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 10),
                    child: compact
                        ? Column(
                            children: [
                              _buildPIDPanel(
                                'ANGLE PID',
                                _angleP,
                                _angleI,
                                _angleD,
                                _anglePCtrl,
                                _angleICtrl,
                                _angleDCtrl,
                                (v) => _updatePidValue(() => _angleP = v),
                                (v) => _updatePidValue(() => _angleI = v),
                                (v) => _updatePidValue(() => _angleD = v),
                                _sendAnglePID,
                              ),
                              _buildPIDPanel(
                                'SPEED PID',
                                _speedP,
                                _speedI,
                                _speedD,
                                _speedPCtrl,
                                _speedICtrl,
                                _speedDCtrl,
                                (v) => _updatePidValue(() => _speedP = v),
                                (v) => _updatePidValue(() => _speedI = v),
                                (v) => _updatePidValue(() => _speedD = v),
                                _sendSpeedPID,
                              ),
                            ],
                          )
                        : Row(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Expanded(
                                child: _buildPIDPanel(
                                  'ANGLE PID',
                                  _angleP,
                                  _angleI,
                                  _angleD,
                                  _anglePCtrl,
                                  _angleICtrl,
                                  _angleDCtrl,
                                  (v) => _updatePidValue(() => _angleP = v),
                                  (v) => _updatePidValue(() => _angleI = v),
                                  (v) => _updatePidValue(() => _angleD = v),
                                  _sendAnglePID,
                                ),
                              ),
                              Expanded(
                                child: _buildPIDPanel(
                                  'SPEED PID',
                                  _speedP,
                                  _speedI,
                                  _speedD,
                                  _speedPCtrl,
                                  _speedICtrl,
                                  _speedDCtrl,
                                  (v) => _updatePidValue(() => _speedP = v),
                                  (v) => _updatePidValue(() => _speedI = v),
                                  (v) => _updatePidValue(() => _speedD = v),
                                  _sendSpeedPID,
                                ),
                              ),
                            ],
                          ),
                  ),
                ],
              ),
            ),
            _buildPidEditorOverlay(),
          ],
        );
      },
    );
  }
}
