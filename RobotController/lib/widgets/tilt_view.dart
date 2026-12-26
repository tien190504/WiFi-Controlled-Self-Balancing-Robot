import 'dart:math';

import 'package:flutter/material.dart';

import '../theme/app_theme.dart';

/// Tilt visualizer for Gravity mode.
/// Shows crosshair reticle with a cyan dot indicating phone tilt.
class TiltView extends StatelessWidget {
  final double tiltX;
  final double tiltY;

  const TiltView({super.key, this.tiltX = 0, this.tiltY = 0});

  @override
  Widget build(BuildContext context) {
    return SizedBox.expand(
      child: CustomPaint(
        painter: _TiltPainter(tiltX: tiltX, tiltY: tiltY),
      ),
    );
  }
}

class _TiltPainter extends CustomPainter {
  final double tiltX;
  final double tiltY;

  _TiltPainter({required this.tiltX, required this.tiltY});

  @override
  void paint(Canvas canvas, Size size) {
    final centerX = size.width / 2;
    final centerY = size.height / 2;
    final radius = min(size.width, size.height) / 2 - 30;
    if (radius <= 0) {
      return;
    }

    canvas.drawCircle(
      Offset(centerX, centerY),
      radius,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2.5
        ..color = AppColors.gridDivider,
    );

    final ringPaint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.5
      ..color = AppColors.primaryAccent.withValues(alpha: 0.12);
    canvas.drawCircle(Offset(centerX, centerY), radius * 0.33, ringPaint);
    canvas.drawCircle(Offset(centerX, centerY), radius * 0.66, ringPaint);

    final crossPaint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1
      ..color = AppColors.primaryAccent.withValues(alpha: 0.2);
    canvas.drawLine(
      Offset(centerX, centerY - radius),
      Offset(centerX, centerY + radius),
      crossPaint,
    );
    canvas.drawLine(
      Offset(centerX - radius, centerY),
      Offset(centerX + radius, centerY),
      crossPaint,
    );

    final deadzonePaint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.5
      ..color = AppColors.tertiaryAccent.withValues(alpha: 0.4);
    canvas.drawCircle(Offset(centerX, centerY), radius * 0.15, deadzonePaint);

    final arrowStyle = TextStyle(
      color: AppColors.primaryAccent.withValues(alpha: 0.3),
      fontSize: 18,
    );
    final arrowOffset = radius + 20;
    _drawText(canvas, '^', Offset(centerX, centerY - arrowOffset), arrowStyle);
    _drawText(canvas, 'v', Offset(centerX, centerY + arrowOffset), arrowStyle);
    _drawText(canvas, '<', Offset(centerX - arrowOffset, centerY), arrowStyle);
    _drawText(canvas, '>', Offset(centerX + arrowOffset, centerY), arrowStyle);

    final dotX = centerX + tiltX.clamp(-1.0, 1.0) * (radius - 18);
    final dotY = centerY + tiltY.clamp(-1.0, 1.0) * (radius - 18);

    canvas.drawCircle(
      Offset(dotX, dotY),
      36,
      Paint()..color = AppColors.primaryAccent.withValues(alpha: 0.15),
    );
    canvas.drawCircle(
      Offset(dotX, dotY),
      14,
      Paint()..color = AppColors.primaryAccent,
    );

    _drawText(
      canvas,
      'TILT TO CONTROL',
      Offset(centerX, centerY - radius - 18),
      const TextStyle(color: AppColors.textSecondary, fontSize: 13),
    );
  }

  void _drawText(Canvas canvas, String text, Offset position, TextStyle style) {
    final textPainter = TextPainter(
      text: TextSpan(text: text, style: style),
      textDirection: TextDirection.ltr,
    )..layout();
    textPainter.paint(
      canvas,
      position - Offset(textPainter.width / 2, textPainter.height / 2),
    );
  }

  @override
  bool shouldRepaint(covariant _TiltPainter oldDelegate) {
    return oldDelegate.tiltX != tiltX || oldDelegate.tiltY != tiltY;
  }
}
