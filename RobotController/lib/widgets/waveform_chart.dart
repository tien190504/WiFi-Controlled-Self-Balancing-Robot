import 'dart:math';

import 'package:flutter/material.dart';

import '../theme/app_theme.dart';

/// Real-time waveform chart.
/// Ring buffer of up to 300 data points, drawn as a scrolling line.
class WaveformChart extends StatelessWidget {
  final List<double> dataPoints;
  final double yRange;
  final bool isPaused;

  const WaveformChart({
    super.key,
    required this.dataPoints,
    this.yRange = 30,
    this.isPaused = false,
  });

  @override
  Widget build(BuildContext context) {
    return SizedBox.expand(
      child: CustomPaint(
        painter: _WaveformPainter(dataPoints: dataPoints, yRange: yRange),
      ),
    );
  }
}

class _WaveformPainter extends CustomPainter {
  final List<double> dataPoints;
  final double yRange;
  static const int maxPoints = 300;

  _WaveformPainter({required this.dataPoints, required this.yRange});

  @override
  void paint(Canvas canvas, Size size) {
    final marginLeft = max(56.0, size.width * 0.07);
    const marginRight = 18.0;
    const marginTop = 24.0;
    const marginBottom = 46.0;

    final chartWidth = size.width - marginLeft - marginRight;
    final chartHeight = size.height - marginTop - marginBottom;
    if (chartWidth <= 0 || chartHeight <= 0) {
      return;
    }

    final chartLeft = marginLeft;
    final chartTop = marginTop;
    final chartRight = chartLeft + chartWidth;
    final chartBottom = chartTop + chartHeight;

    final borderPaint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.5
      ..color = AppColors.gridDivider;

    canvas.drawRect(
      Rect.fromLTRB(chartLeft, chartTop, chartRight, chartBottom),
      borderPaint,
    );

    const horizontalLines = 6;
    for (var i = 0; i <= horizontalLines; i++) {
      final y = chartTop + (chartHeight / horizontalLines) * i;
      canvas.drawLine(
        Offset(chartLeft, y),
        Offset(chartRight, y),
        Paint()
          ..strokeWidth = 0.5
          ..color = AppColors.gridDivider,
      );

      final labelValue = yRange - (2 * yRange / horizontalLines) * i;
      _drawText(
        canvas,
        '${labelValue.toStringAsFixed(0)} deg',
        Offset(chartLeft - 8, y),
        const TextStyle(color: AppColors.textSecondary, fontSize: 11),
        align: TextAlign.right,
      );
    }

    const verticalLines = 12;
    for (var i = 0; i <= verticalLines; i++) {
      final x = chartLeft + (chartWidth / verticalLines) * i;
      canvas.drawLine(
        Offset(x, chartTop),
        Offset(x, chartBottom),
        Paint()
          ..strokeWidth = 0.5
          ..color = AppColors.gridDivider.withValues(alpha: 0.9),
      );
    }

    final zeroY = chartTop + chartHeight / 2;
    _drawDashedLine(
      canvas,
      Offset(chartLeft, zeroY),
      Offset(chartRight, zeroY),
      Paint()
        ..strokeWidth = 1.5
        ..color = AppColors.tertiaryAccent,
    );

    _drawText(
      canvas,
      'Time (s)',
      Offset(chartLeft + chartWidth / 2, chartBottom + 28),
      const TextStyle(color: AppColors.textSecondary, fontSize: 12),
    );

    canvas.save();
    canvas.translate(18, chartTop + chartHeight / 2);
    canvas.rotate(-pi / 2);
    _drawText(
      canvas,
      'Angle (deg)',
      Offset.zero,
      const TextStyle(color: AppColors.textSecondary, fontSize: 12),
    );
    canvas.restore();

    if (dataPoints.length > 1) {
      final waveformPath = Path();
      final stepX = chartWidth / (maxPoints - 1);

      for (var i = 0; i < dataPoints.length; i++) {
        final x = chartLeft + i * stepX;
        final normalized = (dataPoints[i] + yRange) / (2 * yRange);
        final y = chartBottom - normalized.clamp(0.0, 1.0) * chartHeight;

        if (i == 0) {
          waveformPath.moveTo(x, y);
        } else {
          waveformPath.lineTo(x, y);
        }
      }

      canvas.drawPath(
        waveformPath,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = 2.5
          ..color = AppColors.danger
          ..strokeCap = StrokeCap.round
          ..strokeJoin = StrokeJoin.round,
      );
    }

    final legendY = chartTop + 16;
    final angleLegendX = chartLeft + 16;
    canvas.drawCircle(
      Offset(angleLegendX, legendY),
      5,
      Paint()..color = AppColors.danger,
    );
    _drawText(
      canvas,
      'Angle',
      Offset(angleLegendX + 14, legendY),
      const TextStyle(color: Colors.white, fontSize: 12),
      align: TextAlign.left,
    );

    final targetLegendX = angleLegendX + 96;
    canvas.drawCircle(
      Offset(targetLegendX, legendY),
      5,
      Paint()..color = AppColors.tertiaryAccent,
    );
    _drawText(
      canvas,
      'Target',
      Offset(targetLegendX + 14, legendY),
      const TextStyle(color: Colors.white, fontSize: 12),
      align: TextAlign.left,
    );
  }

  void _drawDashedLine(Canvas canvas, Offset start, Offset end, Paint paint) {
    const dashLength = 10.0;
    const gapLength = 5.0;
    var x = start.dx;
    while (x < end.dx) {
      canvas.drawLine(
        Offset(x, start.dy),
        Offset(min(x + dashLength, end.dx), start.dy),
        paint,
      );
      x += dashLength + gapLength;
    }
  }

  void _drawText(
    Canvas canvas,
    String text,
    Offset position,
    TextStyle style, {
    TextAlign align = TextAlign.center,
  }) {
    final textPainter = TextPainter(
      text: TextSpan(text: text, style: style),
      textDirection: TextDirection.ltr,
    )..layout();

    double dx;
    if (align == TextAlign.right) {
      dx = position.dx - textPainter.width;
    } else if (align == TextAlign.left) {
      dx = position.dx;
    } else {
      dx = position.dx - textPainter.width / 2;
    }

    textPainter.paint(canvas, Offset(dx, position.dy - textPainter.height / 2));
  }

  @override
  bool shouldRepaint(covariant _WaveformPainter oldDelegate) {
    return oldDelegate.dataPoints != dataPoints || oldDelegate.yRange != yRange;
  }
}
