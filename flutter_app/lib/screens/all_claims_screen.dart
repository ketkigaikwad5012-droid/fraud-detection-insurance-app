import 'package:flutter/material.dart';
import '../models/claim.dart';
import '../services/api_service.dart';
import '../widgets/verdict_badge.dart';
import 'result_screen.dart';

class AllClaimsScreen extends StatefulWidget {
  const AllClaimsScreen({super.key});

  @override
  State<AllClaimsScreen> createState() => _AllClaimsScreenState();
}

class _AllClaimsScreenState extends State<AllClaimsScreen> {
  List<Claim> _claims = [];
  bool _loading = true;
  String? _error;
  String _filter = 'All';
  String _search = '';

  final _searchController = TextEditingController();

  @override
  void initState() {
    super.initState();
    _loadClaims();
  }

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  Future<void> _loadClaims() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final claims = await ApiService.getClaims();
      setState(() => _claims = claims);
    } catch (e) {
      setState(
          () => _error = e.toString().replaceAll('Exception: ', ''));
    } finally {
      setState(() => _loading = false);
    }
  }

  List<Claim> get _filtered {
    return _claims.where((c) {
      final matchFilter =
          _filter == 'All' || c.fraudLabel == _filter;
      final matchSearch = _search.isEmpty ||
          c.id.toString().contains(_search) ||
          (c.damageType ?? '')
              .toLowerCase()
              .contains(_search.toLowerCase()) ||
          (c.claimedDamage ?? '')
              .toLowerCase()
              .contains(_search.toLowerCase());
      return matchFilter && matchSearch;
    }).toList();
  }

  void _openClaim(Claim claim) async {
    try {
      final detail = await ApiService.getClaimDetail(claim.id);
      if (mounted) {
        Navigator.push(
          context,
          MaterialPageRoute(
            builder: (_) => ResultScreen(claim: detail),
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Could not load claim: $e'),
            backgroundColor: const Color(0xFFDC2626),
          ),
        );
      }
    }
  }

  void _confirmDelete(Claim claim) {
    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(16)),
        title: const Text('Delete Claim',
            style: TextStyle(fontWeight: FontWeight.w700)),
        content: Text(
            'Delete Claim #${claim.id.toString().padLeft(4, '0')}? This cannot be undone.'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Cancel',
                style: TextStyle(color: Color(0xFF6B7280))),
          ),
          ElevatedButton(
            onPressed: () async {
              Navigator.pop(ctx);
              try {
                await ApiService.deleteClaim(claim.id);
                _loadClaims();
                if (mounted) {
                  ScaffoldMessenger.of(context).showSnackBar(
                    const SnackBar(
                      content: Text('Claim deleted'),
                      backgroundColor: Color(0xFF374151),
                    ),
                  );
                }
              } catch (e) {
                if (mounted) {
                  ScaffoldMessenger.of(context).showSnackBar(
                    SnackBar(
                      content: Text('Delete failed: $e'),
                      backgroundColor: const Color(0xFFDC2626),
                    ),
                  );
                }
              }
            },
            style: ElevatedButton.styleFrom(
              backgroundColor: const Color(0xFFDC2626),
              foregroundColor: Colors.white,
              shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(8)),
              elevation: 0,
            ),
            child: const Text('Delete'),
          ),
        ],
      ),
    );
  }

  String _formatDate(DateTime dt) {
    final months = [
      'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
      'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'
    ];
    return '${dt.day} ${months[dt.month - 1]} ${dt.year}';
  }

  @override
  Widget build(BuildContext context) {
    final filtered = _filtered;

    return Scaffold(
      backgroundColor: const Color(0xFFF1F5F9),
      body: SafeArea(
        child: Column(
          children: [
            // Header
            Container(
              padding: const EdgeInsets.fromLTRB(20, 24, 20, 16),
              color: const Color(0xFF0F172A),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'Claims History',
                    style: TextStyle(
                      fontSize: 22,
                      fontWeight: FontWeight.w800,
                      color: Colors.white,
                    ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    '${_claims.length} total claims submitted',
                    style: const TextStyle(
                      fontSize: 13,
                      color: Color(0xFF64748B),
                    ),
                  ),
                  const SizedBox(height: 16),

                  // Search bar
                  Container(
                    height: 42,
                    decoration: BoxDecoration(
                      color: const Color(0xFF1E293B),
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: TextField(
                      controller: _searchController,
                      style: const TextStyle(
                          color: Colors.white, fontSize: 13),
                      onChanged: (v) =>
                          setState(() => _search = v),
                      decoration: const InputDecoration(
                        hintText: 'Search by ID or damage type...',
                        hintStyle: TextStyle(
                            color: Color(0xFF475569), fontSize: 13),
                        prefixIcon: Icon(Icons.search,
                            color: Color(0xFF475569), size: 20),
                        border: InputBorder.none,
                        contentPadding:
                            EdgeInsets.symmetric(vertical: 11),
                      ),
                    ),
                  ),
                ],
              ),
            ),

            // Filter chips
            Container(
              color: const Color(0xFF0F172A),
              padding:
                  const EdgeInsets.fromLTRB(16, 0, 16, 14),
              child: SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: Row(
                  children: ['All', 'Genuine', 'Suspicious', 'Fraudulent']
                      .map((f) => _FilterChip(
                            label: f,
                            isActive: _filter == f,
                            onTap: () =>
                                setState(() => _filter = f),
                          ))
                      .toList(),
                ),
              ),
            ),

            // Results count
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 14, 20, 8),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(
                    '${filtered.length} result${filtered.length == 1 ? '' : 's'}',
                    style: const TextStyle(
                      fontSize: 13,
                      fontWeight: FontWeight.w600,
                      color: Color(0xFF6B7280),
                    ),
                  ),
                  GestureDetector(
                    onTap: _loadClaims,
                    child: const Row(
                      children: [
                        Icon(Icons.refresh,
                            size: 16, color: Color(0xFF1D4ED8)),
                        SizedBox(width: 4),
                        Text(
                          'Refresh',
                          style: TextStyle(
                            fontSize: 13,
                            color: Color(0xFF1D4ED8),
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),

            // Claims list
            Expanded(
              child: _loading
                  ? const Center(
                      child: CircularProgressIndicator(
                        color: Color(0xFF1D4ED8),
                      ),
                    )
                  : _error != null
                      ? Center(
                          child: Padding(
                            padding: const EdgeInsets.all(24),
                            child: Column(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                const Icon(Icons.wifi_off_outlined,
                                    size: 48,
                                    color: Color(0xFFDC2626)),
                                const SizedBox(height: 12),
                                const Text(
                                  'Could not connect to backend',
                                  style: TextStyle(
                                    fontSize: 15,
                                    fontWeight: FontWeight.w600,
                                    color: Color(0xFFDC2626),
                                  ),
                                ),
                                const SizedBox(height: 16),
                                ElevatedButton.icon(
                                  onPressed: _loadClaims,
                                  icon: const Icon(Icons.refresh,
                                      size: 16),
                                  label: const Text('Retry'),
                                  style: ElevatedButton.styleFrom(
                                    backgroundColor:
                                        const Color(0xFF1D4ED8),
                                    foregroundColor: Colors.white,
                                    elevation: 0,
                                    shape: RoundedRectangleBorder(
                                        borderRadius:
                                            BorderRadius.circular(8)),
                                  ),
                                ),
                              ],
                            ),
                          ),
                        )
                      : filtered.isEmpty
                          ? Center(
                              child: Column(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  const Icon(
                                      Icons.search_off_outlined,
                                      size: 48,
                                      color: Color(0xFFD1D5DB)),
                                  const SizedBox(height: 12),
                                  Text(
                                    _claims.isEmpty
                                        ? 'No claims yet'
                                        : 'No claims match your filter',
                                    style: const TextStyle(
                                      fontSize: 15,
                                      fontWeight: FontWeight.w600,
                                      color: Color(0xFF374151),
                                    ),
                                  ),
                                ],
                              ),
                            )
                          : RefreshIndicator(
                              onRefresh: _loadClaims,
                              color: const Color(0xFF1D4ED8),
                              child: ListView.separated(
                                padding: const EdgeInsets.fromLTRB(
                                    20, 4, 20, 20),
                                itemCount: filtered.length,
                                separatorBuilder: (_, __) =>
                                    const SizedBox(height: 10),
                                itemBuilder: (_, i) {
                                  final claim = filtered[i];
                                  return Dismissible(
                                    key: Key('claim_${claim.id}'),
                                    direction:
                                        DismissDirection.endToStart,
                                    background: Container(
                                      alignment: Alignment.centerRight,
                                      padding: const EdgeInsets.only(
                                          right: 20),
                                      decoration: BoxDecoration(
                                        color: const Color(0xFFDC2626),
                                        borderRadius:
                                            BorderRadius.circular(14),
                                      ),
                                      child: const Icon(
                                          Icons.delete_outline,
                                          color: Colors.white,
                                          size: 26),
                                    ),
                                    confirmDismiss: (_) async {
                                      _confirmDelete(claim);
                                      return false;
                                    },
                                    child: GestureDetector(
                                      onTap: () => _openClaim(claim),
                                      child: Container(
                                        padding:
                                            const EdgeInsets.all(16),
                                        decoration: BoxDecoration(
                                          color: Colors.white,
                                          borderRadius:
                                              BorderRadius.circular(14),
                                          boxShadow: const [
                                            BoxShadow(
                                              color: Color(0x0A000000),
                                              blurRadius: 8,
                                              offset: Offset(0, 2),
                                            ),
                                          ],
                                        ),
                                        child: Row(
                                          children: [
                                            // Risk score circle
                                            Container(
                                              width: 48,
                                              height: 48,
                                              decoration: BoxDecoration(
                                                color: claim.riskScore >=
                                                        70
                                                    ? const Color(
                                                        0xFFFEF2F2)
                                                    : claim.riskScore >=
                                                            40
                                                        ? const Color(
                                                            0xFFFFF7ED)
                                                        : const Color(
                                                            0xFFF0FDF4),
                                                borderRadius:
                                                    BorderRadius.circular(
                                                        12),
                                              ),
                                              child: Center(
                                                child: Text(
                                                  '${claim.riskScore}',
                                                  style: TextStyle(
                                                    fontSize: 15,
                                                    fontWeight:
                                                        FontWeight.w800,
                                                    color: claim.riskScore >=
                                                            70
                                                        ? const Color(
                                                            0xFFDC2626)
                                                        : claim.riskScore >=
                                                                40
                                                            ? const Color(
                                                                0xFFEA580C)
                                                            : const Color(
                                                                0xFF16A34A),
                                                  ),
                                                ),
                                              ),
                                            ),
                                            const SizedBox(width: 12),

                                            // Claim info
                                            Expanded(
                                              child: Column(
                                                crossAxisAlignment:
                                                    CrossAxisAlignment
                                                        .start,
                                                children: [
                                                  Text(
                                                    'Claim #${claim.id.toString().padLeft(4, '0')}',
                                                    style: const TextStyle(
                                                      fontSize: 14,
                                                      fontWeight:
                                                          FontWeight.w700,
                                                      color: Color(
                                                          0xFF111827),
                                                    ),
                                                  ),
                                                  const SizedBox(
                                                      height: 3),
                                                  Text(
                                                    _formatDate(
                                                        claim.submittedAt),
                                                    style: const TextStyle(
                                                      fontSize: 12,
                                                      color: Color(
                                                          0xFF9CA3AF),
                                                    ),
                                                  ),
                                                  if (claim.damageType !=
                                                      null) ...[
                                                    const SizedBox(
                                                        height: 3),
                                                    Text(
                                                      '${claim.damageType} · ${claim.severity}',
                                                      style: const TextStyle(
                                                        fontSize: 12,
                                                        color: Color(
                                                            0xFF6B7280),
                                                      ),
                                                    ),
                                                  ],
                                                ],
                                              ),
                                            ),

                                            // Verdict + arrow
                                            Column(
                                              crossAxisAlignment:
                                                  CrossAxisAlignment.end,
                                              children: [
                                                VerdictBadge(
                                                    label:
                                                        claim.fraudLabel),
                                                const SizedBox(height: 6),
                                                const Icon(
                                                    Icons
                                                        .arrow_forward_ios,
                                                    size: 12,
                                                    color:
                                                        Color(0xFFD1D5DB)),
                                              ],
                                            ),
                                          ],
                                        ),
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

class _FilterChip extends StatelessWidget {
  final String label;
  final bool isActive;
  final VoidCallback onTap;

  const _FilterChip({
    required this.label,
    required this.isActive,
    required this.onTap,
  });

  Color get _activeColor {
    switch (label) {
      case 'Fraudulent':
        return const Color(0xFFDC2626);
      case 'Suspicious':
        return const Color(0xFFEA580C);
      case 'Genuine':
        return const Color(0xFF16A34A);
      default:
        return const Color(0xFF1D4ED8);
    }
  }

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        margin: const EdgeInsets.only(right: 8),
        padding: const EdgeInsets.symmetric(
            horizontal: 16, vertical: 7),
        decoration: BoxDecoration(
          color: isActive ? _activeColor : const Color(0xFF1E293B),
          borderRadius: BorderRadius.circular(20),
          border: Border.all(
            color: isActive
                ? _activeColor
                : const Color(0xFF334155),
          ),
        ),
        child: Text(
          label,
          style: TextStyle(
            fontSize: 13,
            fontWeight:
                isActive ? FontWeight.w700 : FontWeight.w500,
            color: isActive ? Colors.white : const Color(0xFF94A3B8),
          ),
        ),
      ),
    );
  }
}