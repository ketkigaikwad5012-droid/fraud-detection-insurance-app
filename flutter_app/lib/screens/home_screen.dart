import 'package:flutter/material.dart';
import '../models/user.dart';
import 'dashboard_screen.dart';
import 'submit_claim_screen.dart';
import 'all_claims_screen.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  int _currentIndex = 0;
  late User _user;
  bool _userLoaded = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (!_userLoaded) {
      _user = ModalRoute.of(context)!.settings.arguments as User;
      _userLoaded = true;
    }
  }

  void _onTabTapped(int index) {
    setState(() => _currentIndex = index);
  }

  @override
  Widget build(BuildContext context) {
    final screens = _user.isCompany
        ? [
            DashboardScreen(
              user: _user,
              onNavigate: (index) => _onTabTapped(index),
            ),
            const AllClaimsScreen(showHeatmap: true),
          ]
        : [
            SubmitClaimScreen(onNavigate: _onTabTapped),
            const AllClaimsScreen(statusOnly: true),
          ];

    return Scaffold(
      backgroundColor: const Color(0xFFF1F5F9),
      body: IndexedStack(
        index: _currentIndex,
        children: screens,
      ),
      bottomNavigationBar: Container(
        decoration: const BoxDecoration(
          color: Colors.white,
          boxShadow: [
            BoxShadow(
              color: Color(0x1A000000),
              blurRadius: 20,
              offset: Offset(0, -4),
            ),
          ],
        ),
        child: SafeArea(
          child: Padding(
            padding: const EdgeInsets.symmetric(
                horizontal: 8, vertical: 8),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceAround,
              children: [
                _NavItem(
                  icon: _user.isCompany
                      ? Icons.dashboard_outlined
                      : Icons.add_circle_outline,
                  activeIcon: _user.isCompany
                      ? Icons.dashboard
                      : Icons.add_circle,
                  label: _user.isCompany ? 'Dashboard' : 'Submit',
                  isActive: _currentIndex == 0,
                  onTap: () => _onTabTapped(0),
                ),
                if (_user.isCompany) const SizedBox(width: 52),
                _NavItem(
                  icon: Icons.history_outlined,
                  activeIcon: Icons.history,
                  label: 'History',
                  isActive: _currentIndex == 1,
                  onTap: () => _onTabTapped(1),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _NavItem extends StatelessWidget {
  final IconData icon;
  final IconData activeIcon;
  final String label;
  final bool isActive;
  final bool isPrimary;
  final VoidCallback onTap;

  const _NavItem({
    required this.icon,
    required this.activeIcon,
    required this.label,
    required this.isActive,
    required this.onTap,
    this.isPrimary = false,
  });

  @override
  Widget build(BuildContext context) {
    final color = isActive
        ? const Color(0xFF1D4ED8)
        : const Color(0xFF94A3B8);

    if (isPrimary) {
      return GestureDetector(
        onTap: onTap,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              width: 52,
              height: 52,
              decoration: BoxDecoration(
                color: isActive
                    ? const Color(0xFF1D4ED8)
                    : const Color(0xFFEFF6FF),
                borderRadius: BorderRadius.circular(16),
                boxShadow: isActive
                    ? [
                        BoxShadow(
                          color: const Color(0xFF1D4ED8).withOpacity(0.35),
                          blurRadius: 12,
                          offset: const Offset(0, 4),
                        )
                      ]
                    : [],
              ),
              child: Icon(
                isActive ? activeIcon : icon,
                color: isActive
                    ? Colors.white
                    : const Color(0xFF1D4ED8),
                size: 28,
              ),
            ),
            const SizedBox(height: 4),
            Text(
              label,
              style: TextStyle(
                fontSize: 11,
                fontWeight:
                    isActive ? FontWeight.w700 : FontWeight.w500,
                color: color,
              ),
            ),
          ],
        ),
      );
    }

    return GestureDetector(
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              isActive ? activeIcon : icon,
              color: color,
              size: 26,
            ),
            const SizedBox(height: 4),
            Text(
              label,
              style: TextStyle(
                fontSize: 11,
                fontWeight:
                    isActive ? FontWeight.w700 : FontWeight.w500,
                color: color,
              ),
            ),
          ],
        ),
      ),
    );
  }
}