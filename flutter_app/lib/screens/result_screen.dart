import 'package:flutter/material.dart';
import '../models/claim.dart';
import '../widgets/verdict_badge.dart';
import '../widgets/risk_gauge.dart';
import '../services/api_service.dart';

class ResultScreen extends StatelessWidget {
  final Claim claim;
  final bool showHeatmap;

  const ResultScreen({
    super.key,
    required this.claim,
    this.showHeatmap = true,
  });

  String _formatDate(DateTime dt) {
    final months = [
      'Jan',
      'Feb',
      'Mar',
      'Apr',
      'May',
      'Jun',
      'Jul',
      'Aug',
      'Sep',
      'Oct',
      'Nov',
      'Dec',
    ];
    return '${dt.day} ${months[dt.month - 1]} ${dt.year}  '
        '${dt.hour.toString().padLeft(2, '0')}:'
        '${dt.minute.toString().padLeft(2, '0')}';
  }

  Future<void> _reviewClaim(BuildContext context, bool approve) async {
    if (approve) {
      await ApiService.approveClaim(claim.id);
    } else {
      final reasonController = TextEditingController();
      final reason = await showDialog<String>(
        context: context,
        builder: (dialogContext) => AlertDialog(
          title: const Text('Reject claim'),
          content: TextField(
            controller: reasonController,
            maxLines: 4,
            decoration: const InputDecoration(hintText: 'Enter rejection reason'),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(dialogContext),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(dialogContext, reasonController.text.trim()),
              child: const Text('Reject'),
            ),
          ],
        ),
      );
      reasonController.dispose();
      if (reason == null || reason.isEmpty) return;
      await ApiService.rejectClaim(claim.id, reason);
    }
    if (context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(approve ? 'Claim approved' : 'Claim rejected')),
      );
      Navigator.pop(context);
    }
  }

  Color get _verdictColor {
    switch (claim.fraudLabel) {
      case 'Fraudulent':
        return const Color(0xFFDC2626);
      case 'Suspicious':
        return const Color(0xFFEA580C);
      default:
        return const Color(0xFF16A34A);
    }
  }

  Color get _verdictBg {
    switch (claim.fraudLabel) {
      case 'Fraudulent':
        return const Color(0xFFFEF2F2);
      case 'Suspicious':
        return const Color(0xFFFFF7ED);
      default:
        return const Color(0xFFF0FDF4);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFFF1F5F9),
      body: SafeArea(
        child: CustomScrollView(
          slivers: [
            // Header
            SliverToBoxAdapter(
              child: Container(
                padding: const EdgeInsets.fromLTRB(20, 16, 20, 20),
                color: const Color(0xFF0F172A),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    GestureDetector(
                      onTap: () => Navigator.pop(context),
                      child: const Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Icon(
                            Icons.arrow_back_ios,
                            color: Color(0xFF60A5FA),
                            size: 16,
                          ),
                          Text(
                            'Back',
                            style: TextStyle(
                              color: Color(0xFF60A5FA),
                              fontSize: 14,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 14),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'Claim #${claim.id.toString().padLeft(4, '0')}',
                              style: const TextStyle(
                                fontSize: 20,
                                fontWeight: FontWeight.w800,
                                color: Colors.white,
                              ),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              _formatDate(claim.submittedAt),
                              style: const TextStyle(
                                fontSize: 12,
                                color: Color(0xFF64748B),
                              ),
                            ),
                          ],
                        ),
                        VerdictBadge(label: claim.fraudLabel, large: true),
                      ],
                    ),
                  ],
                ),
              ),
            ),

            SliverPadding(
              padding: const EdgeInsets.all(20),
              sliver: SliverList(
                delegate: SliverChildListDelegate([
                  // Verdict banner
                  Container(
                    width: double.infinity,
                    padding: const EdgeInsets.all(16),
                    decoration: BoxDecoration(
                      color: _verdictBg,
                      borderRadius: BorderRadius.circular(14),
                      border: Border.all(color: _verdictColor.withOpacity(0.3)),
                    ),
                    child: Row(
                      children: [
                        Icon(
                          claim.fraudLabel == 'Genuine'
                              ? Icons.check_circle
                              : claim.fraudLabel == 'Suspicious'
                              ? Icons.warning_amber_rounded
                              : Icons.dangerous,
                          color: _verdictColor,
                          size: 32,
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                claim.fraudLabel == 'Genuine'
                                    ? 'Claim Appears Genuine'
                                    : claim.fraudLabel == 'Suspicious'
                                    ? 'Claim Requires Review'
                                    : 'Fraudulent Claim Detected',
                                style: TextStyle(
                                  fontSize: 15,
                                  fontWeight: FontWeight.w700,
                                  color: _verdictColor,
                                ),
                              ),
                              const SizedBox(height: 2),
                              Text(
                                claim.fraudLabel == 'Genuine'
                                    ? 'No significant contradictions found between image and claim.'
                                    : claim.fraudLabel == 'Suspicious'
                                    ? 'Minor inconsistencies detected. Manual review recommended.'
                                    : 'Significant contradictions detected between image and claim.',
                                style: const TextStyle(
                                  fontSize: 12,
                                  color: Color(0xFF6B7280),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ),

                  const SizedBox(height: 16),

                  // Action banner
                  Container(
                    width: double.infinity,
                    padding: const EdgeInsets.all(16),
                    decoration: BoxDecoration(
                      color: claim.fraudLabel == 'Genuine'
                          ? const Color(0xFF166534)
                          : claim.fraudLabel == 'Suspicious'
                          ? const Color(0xFF9A3412)
                          : const Color(0xFF7F1D1D),
                      borderRadius: BorderRadius.circular(14),
                    ),
                    child: Row(
                      children: [
                        Icon(
                          claim.fraudLabel == 'Genuine'
                              ? Icons.thumb_up
                              : claim.fraudLabel == 'Suspicious'
                              ? Icons.person_search
                              : Icons.block,
                          color: Colors.white,
                          size: 28,
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                claim.fraudLabel == 'Genuine'
                                    ? 'Claim Can Be Approved'
                                    : claim.fraudLabel == 'Suspicious'
                                    ? 'Manual Review Required'
                                    : 'Claim Rejected',
                                style: const TextStyle(
                                  fontSize: 16,
                                  fontWeight: FontWeight.w800,
                                  color: Colors.white,
                                ),
                              ),
                              const SizedBox(height: 2),
                              Text(
                                claim.fraudLabel == 'Genuine'
                                    ? 'No fraud detected. This claim is valid and can be approved for settlement.'
                                    : claim.fraudLabel == 'Suspicious'
                                    ? 'Minor inconsistencies found. Assign to a surveyor for physical inspection before approval.'
                                    : 'Significant fraud indicators detected. This claim should be rejected and flagged for investigation.',
                                style: const TextStyle(
                                  fontSize: 12,
                                  color: Colors.white70,
                                  height: 1.4,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 16),
                  Container(
                    width: double.infinity,
                    padding: const EdgeInsets.all(16),
                    decoration: BoxDecoration(
                      color: claim.status.toUpperCase() == 'APPROVED'
                          ? const Color(0xFFF0FDF4)
                          : claim.status.toUpperCase() == 'REJECTED'
                              ? const Color(0xFFFEF2F2)
                              : const Color(0xFFFFFBEB),
                      borderRadius: BorderRadius.circular(14),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Claim status: ${claim.status}',
                          style: const TextStyle(
                            fontSize: 15,
                            fontWeight: FontWeight.w700,
                            color: Color(0xFF111827),
                          ),
                        ),
                        if (claim.rejectionReason != null) ...[
                          const SizedBox(height: 6),
                          Text(
                            'Reason: ${claim.rejectionReason}',
                            style: const TextStyle(
                              fontSize: 13,
                              color: Color(0xFF7F1D1D),
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),
                  Container(
                    width: double.infinity,
                    padding: const EdgeInsets.all(20),
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(14),
                      boxShadow: const [
                        BoxShadow(
                          color: Color(0x0A000000),
                          blurRadius: 8,
                          offset: Offset(0, 2),
                        ),
                      ],
                    ),
                    child: Column(
                      children: [
                        const Text(
                          'Risk Assessment',
                          style: TextStyle(
                            fontSize: 14,
                            fontWeight: FontWeight.w700,
                            color: Color(0xFF111827),
                          ),
                        ),
                        const SizedBox(height: 16),
                        RiskGauge(score: claim.riskScore),
                        if (claim.similarityScore != null) ...[
                          const SizedBox(height: 16),
                          Container(
                            padding: const EdgeInsets.symmetric(
                              horizontal: 16,
                              vertical: 10,
                            ),
                            decoration: BoxDecoration(
                              color: const Color(0xFFF8FAFC),
                              borderRadius: BorderRadius.circular(8),
                            ),
                            child: Row(
                              mainAxisAlignment: MainAxisAlignment.center,
                              children: [
                                const Icon(
                                  Icons.compare_arrows,
                                  size: 16,
                                  color: Color(0xFF6B7280),
                                ),
                                const SizedBox(width: 6),
                                Text(
                                  'Image–Text Similarity: '
                                  '${(claim.similarityScore! * 100).toStringAsFixed(0)}%',
                                  style: const TextStyle(
                                    fontSize: 13,
                                    color: Color(0xFF374151),
                                    fontWeight: FontWeight.w600,
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),

                  const SizedBox(height: 16),

                  // Comparison table
                  Container(
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(14),
                      boxShadow: const [
                        BoxShadow(
                          color: Color(0x0A000000),
                          blurRadius: 8,
                          offset: Offset(0, 2),
                        ),
                      ],
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Padding(
                          padding: EdgeInsets.fromLTRB(16, 16, 16, 12),
                          child: Text(
                            'Image vs Claim Comparison',
                            style: TextStyle(
                              fontSize: 14,
                              fontWeight: FontWeight.w700,
                              color: Color(0xFF111827),
                            ),
                          ),
                        ),

                        // Table header
                        Container(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 16,
                            vertical: 10,
                          ),
                          color: const Color(0xFFF8FAFC),
                          child: const Row(
                            children: [
                              Expanded(
                                flex: 2,
                                child: Text(
                                  'Field',
                                  style: TextStyle(
                                    fontSize: 12,
                                    fontWeight: FontWeight.w700,
                                    color: Color(0xFF6B7280),
                                  ),
                                ),
                              ),
                              Expanded(
                                flex: 3,
                                child: Text(
                                  '📷  Image Shows',
                                  style: TextStyle(
                                    fontSize: 12,
                                    fontWeight: FontWeight.w700,
                                    color: Color(0xFF6B7280),
                                  ),
                                ),
                              ),
                              Expanded(
                                flex: 3,
                                child: Text(
                                  '📝  Claim States',
                                  style: TextStyle(
                                    fontSize: 12,
                                    fontWeight: FontWeight.w700,
                                    color: Color(0xFF6B7280),
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),

                        _ComparisonRow(
                          label: 'Type',
                          imageVal: claim.damageType,
                          claimVal: claim.claimedDamage,
                        ),
                        _ComparisonRow(
                          label: 'Severity',
                          imageVal: claim.severity,
                          claimVal: claim.claimedSeverity,
                        ),
                        _ComparisonRow(
                          label: 'Location',
                          imageVal: claim.location,
                          claimVal: claim.claimedLocation,
                          isLast: true,
                        ),
                      ],
                    ),
                  ),

                  const SizedBox(height: 16),

                  // Mismatch reasons
                  Container(
                    padding: const EdgeInsets.all(16),
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(14),
                      boxShadow: const [
                        BoxShadow(
                          color: Color(0x0A000000),
                          blurRadius: 8,
                          offset: Offset(0, 2),
                        ),
                      ],
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Analysis Details',
                          style: TextStyle(
                            fontSize: 14,
                            fontWeight: FontWeight.w700,
                            color: Color(0xFF111827),
                          ),
                        ),
                        const SizedBox(height: 12),
                        ...claim.mismatchReasons.map(
                          (reason) => Padding(
                            padding: const EdgeInsets.only(bottom: 10),
                            child: Row(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Icon(
                                  reason.contains('No contradiction')
                                      ? Icons.check_circle_outline
                                      : Icons.warning_amber_outlined,
                                  size: 18,
                                  color: reason.contains('No contradiction')
                                      ? const Color(0xFF16A34A)
                                      : const Color(0xFFEA580C),
                                ),
                                const SizedBox(width: 10),
                                Expanded(
                                  child: Text(
                                    reason,
                                    style: TextStyle(
                                      fontSize: 13,
                                      color: reason.contains('No contradiction')
                                          ? const Color(0xFF16A34A)
                                          : const Color(0xFF374151),
                                      height: 1.4,
                                    ),
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),

                  const SizedBox(height: 16),

                  // Claim text
                  if (claim.claimText != null) ...[
                    Container(
                      padding: const EdgeInsets.all(16),
                      decoration: BoxDecoration(
                        color: Colors.white,
                        borderRadius: BorderRadius.circular(14),
                        boxShadow: const [
                          BoxShadow(
                            color: Color(0x0A000000),
                            blurRadius: 8,
                            offset: Offset(0, 2),
                          ),
                        ],
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text(
                            '📝  Submitted Description',
                            style: TextStyle(
                              fontSize: 14,
                              fontWeight: FontWeight.w700,
                              color: Color(0xFF111827),
                            ),
                          ),
                          const SizedBox(height: 10),
                          Container(
                            width: double.infinity,
                            padding: const EdgeInsets.all(12),
                            decoration: BoxDecoration(
                              color: const Color(0xFFF8FAFC),
                              borderRadius: BorderRadius.circular(8),
                              border: Border.all(
                                color: const Color(0xFFE5E7EB),
                              ),
                            ),
                            child: Text(
                              claim.claimText!,
                              style: const TextStyle(
                                fontSize: 13,
                                color: Color(0xFF374151),
                                height: 1.6,
                              ),
                            ),
                          ),
                          const SizedBox(height: 10),
                          const Text(
                            'BERT attention highlighting will appear here after model integration',
                            style: TextStyle(
                              fontSize: 11,
                              color: Color(0xFF94A3B8),
                              fontStyle: FontStyle.italic,
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 16),
                  ],

                  if (showHeatmap) ...[
                  // Heatmap placeholder
                  Container(
                    padding: const EdgeInsets.all(16),
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(14),
                      boxShadow: const [
                        BoxShadow(
                          color: Color(0x0A000000),
                          blurRadius: 8,
                          offset: Offset(0, 2),
                        ),
                      ],
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          '📷  Damage Photo + Heatmap',
                          style: TextStyle(
                            fontSize: 14,
                            fontWeight: FontWeight.w700,
                            color: Color(0xFF111827),
                          ),
                        ),
                        const SizedBox(height: 10),
                        Container(
                          height: 160,
                          width: double.infinity,
                          decoration: BoxDecoration(
                            color: const Color(0xFFF8FAFC),
                            borderRadius: BorderRadius.circular(10),
                            border: Border.all(
                              color: const Color(0xFFE5E7EB),
                              style: BorderStyle.solid,
                            ),
                          ),
                          child: claim.heatmapUrl != null
                              ? ClipRRect(
                                  borderRadius: BorderRadius.circular(10),
                                  child: Image.network(
                                    claim.heatmapUrl!,
                                    fit: BoxFit.cover,
                                    errorBuilder: (context, error, stackTrace) {
                                      return const Center(
                                        child: Text(
                                          'Heatmap could not be loaded',
                                          style: TextStyle(
                                            fontSize: 12,
                                            color: Color(0xFF9CA3AF),
                                          ),
                                        ),
                                      );
                                    },
                                  ),
                                )
                              : const Column(
                                  mainAxisAlignment: MainAxisAlignment.center,
                                  children: [
                                    Icon(
                                      Icons.thermostat_outlined,
                                      size: 40,
                                      color: Color(0xFFD1D5DB),
                                    ),
                                    SizedBox(height: 8),
                                    Text(
                                      'Grad-CAM heatmap not available',
                                      style: TextStyle(
                                        fontSize: 13,
                                        fontWeight: FontWeight.w600,
                                        color: Color(0xFF9CA3AF),
                                      ),
                                    ),
                                  ],
                                ),
                        ),
                      ],
                    ),
                  ),

                  const SizedBox(height: 24),
                  ],

                  if (ApiService.currentUser?.isCompany ?? false) ...[
                    Row(
                      children: [
                        Expanded(
                          child: OutlinedButton.icon(
                            onPressed: () => _reviewClaim(context, false),
                            icon: const Icon(Icons.close),
                            label: const Text('Reject'),
                            style: OutlinedButton.styleFrom(
                              foregroundColor: const Color(0xFFDC2626),
                            ),
                          ),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: ElevatedButton.icon(
                            onPressed: () => _reviewClaim(context, true),
                            icon: const Icon(Icons.check),
                            label: const Text('Approve'),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 16),
                  ],

                  // Done button
                  SizedBox(
                    width: double.infinity,
                    height: 50,
                    child: ElevatedButton(
                      onPressed: () => Navigator.pop(context),
                      style: ElevatedButton.styleFrom(
                        backgroundColor: const Color(0xFF1D4ED8),
                        foregroundColor: Colors.white,
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(14),
                        ),
                        elevation: 0,
                      ),
                      child: const Text(
                        'Done',
                        style: TextStyle(
                          fontSize: 15,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(height: 20),
                ]),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

// ── Comparison row widget ─────────────────────────────────

class _ComparisonRow extends StatelessWidget {
  final String label;
  final String? imageVal;
  final String? claimVal;
  final bool isLast;

  const _ComparisonRow({
    required this.label,
    required this.imageVal,
    required this.claimVal,
    this.isLast = false,
  });

  bool get _matches =>
      (imageVal ?? '').toLowerCase() == (claimVal ?? '').toLowerCase();

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      decoration: BoxDecoration(
        border: isLast
            ? null
            : const Border(bottom: BorderSide(color: Color(0xFFF1F5F9))),
      ),
      child: Row(
        children: [
          Expanded(
            flex: 2,
            child: Text(
              label,
              style: const TextStyle(
                fontSize: 13,
                fontWeight: FontWeight.w600,
                color: Color(0xFF374151),
              ),
            ),
          ),
          Expanded(
            flex: 3,
            child: _ValueChip(value: imageVal ?? '—', isMatch: _matches),
          ),
          Expanded(
            flex: 3,
            child: _ValueChip(value: claimVal ?? '—', isMatch: _matches),
          ),
        ],
      ),
    );
  }
}

class _ValueChip extends StatelessWidget {
  final String value;
  final bool isMatch;

  const _ValueChip({required this.value, required this.isMatch});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(
        color: isMatch ? const Color(0xFFF0FDF4) : const Color(0xFFFEF2F2),
        borderRadius: BorderRadius.circular(8),
        border: Border.all(
          color: isMatch ? const Color(0xFFBBF7D0) : const Color(0xFFFECACA),
        ),
      ),
      child: Text(
        value.replaceAll('_', ' '),
        style: TextStyle(
          fontSize: 12,
          fontWeight: FontWeight.w600,
          color: isMatch ? const Color(0xFF15803D) : const Color(0xFFB91C1C),
        ),
        textAlign: TextAlign.center,
      ),
    );
  }
}
