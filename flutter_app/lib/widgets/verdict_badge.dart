import 'package:flutter/material.dart';

class VerdictBadge extends StatelessWidget {
  final String label;
  final bool large;

  const VerdictBadge({
    super.key,
    required this.label,
    this.large = false,
  });

  Color get _bgColor {
    switch (label) {
      case 'Fraudulent':
        return const Color(0xFFFEF2F2);
      case 'Suspicious':
        return const Color(0xFFFFF7ED);
      default:
        return const Color(0xFFF0FDF4);
    }
  }

  Color get _textColor {
    switch (label) {
      case 'Fraudulent':
        return const Color(0xFFDC2626);
      case 'Suspicious':
        return const Color(0xFFEA580C);
      default:
        return const Color(0xFF16A34A);
    }
  }

  Color get _borderColor {
    switch (label) {
      case 'Fraudulent':
        return const Color(0xFFFECACA);
      case 'Suspicious':
        return const Color(0xFFFED7AA);
      default:
        return const Color(0xFFBBF7D0);
    }
  }

  IconData get _icon {
    switch (label) {
      case 'Fraudulent':
        return Icons.dangerous_outlined;
      case 'Suspicious':
        return Icons.warning_amber_outlined;
      default:
        return Icons.check_circle_outline;
    }
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: EdgeInsets.symmetric(
        horizontal: large ? 20 : 12,
        vertical: large ? 10 : 5,
      ),
      decoration: BoxDecoration(
        color: _bgColor,
        border: Border.all(color: _borderColor, width: 1.5),
        borderRadius: BorderRadius.circular(30),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(_icon, color: _textColor, size: large ? 20 : 14),
          const SizedBox(width: 6),
          Text(
            label.toUpperCase(),
            style: TextStyle(
              color: _textColor,
              fontSize: large ? 16 : 12,
              fontWeight: FontWeight.w700,
              letterSpacing: 0.5,
            ),
          ),
        ],
      ),
    );
  }
}