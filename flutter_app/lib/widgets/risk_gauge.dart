import 'dart:math';
import 'package:flutter/material.dart';

class RiskGauge extends StatelessWidget {
  final int score;

  const RiskGauge({super.key, required this.score});

  Color get _color {
    if (score >= 70) return const Color(0xFFDC2626);
    if (score >= 40) return const Color(0xFFEA580C);
    return const Color(0xFF16A34A);
  }

  String get _label {
    if (score >= 70) return 'High Risk';
    if (score >= 40) return 'Medium Risk';
    return 'Low Risk';
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        SizedBox(
          width: 180,
          height: 110,
          child: CustomPaint(
            painter: _GaugePainter(score: score.toDouble()),
          ),
        ),
        const SizedBox(height: 4),
        Text(
          '$score / 100',
          style: TextStyle(
            fontSize: 26,
            fontWeight: FontWeight.w800,
            color: _color,
          ),
        ),
        const SizedBox(height: 2),
        Text(
          _label,
          style: TextStyle(
            fontSize: 13,
            color: _color,
            fontWeight: FontWeight.w600,
          ),
        ),
      ],
    );
  }
}

class _GaugePainter extends CustomPainter {
  final double score;

  _GaugePainter({required this.score});

  Color get _color {
    if (score >= 70) return const Color(0xFFDC2626);
    if (score >= 40) return const Color(0xFFEA580C);
    return const Color(0xFF16A34A);
  }

  @override
  void paint(Canvas canvas, Size size) {
    final center = Offset(size.width / 2, size.height * 0.85);
    final radius = size.width * 0.42;

    // Background arc
    canvas.drawArc(
      Rect.fromCircle(center: center, radius: radius),
      pi,
      pi,
      false,
      Paint()
        ..color = const Color(0xFFE5E7EB)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 14
        ..strokeCap = StrokeCap.round,
    );

    // Progress arc
    canvas.drawArc(
      Rect.fromCircle(center: center, radius: radius),
      pi,
      (score / 100) * pi,
      false,
      Paint()
        ..color = _color
        ..style = PaintingStyle.stroke
        ..strokeWidth = 14
        ..strokeCap = StrokeCap.round,
    );

    // Needle
    final angle = pi + (score / 100) * pi;
    final needleEnd = Offset(
      center.dx + radius * 0.72 * cos(angle),
      center.dy + radius * 0.72 * sin(angle),
    );
    canvas.drawLine(
      center,
      needleEnd,
      Paint()
        ..color = const Color(0xFF1F2937)
        ..strokeWidth = 3
        ..strokeCap = StrokeCap.round,
    );

    // Center dot
    canvas.drawCircle(
      center,
      7,
      Paint()..color = const Color(0xFF1F2937),
    );
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => true;
}