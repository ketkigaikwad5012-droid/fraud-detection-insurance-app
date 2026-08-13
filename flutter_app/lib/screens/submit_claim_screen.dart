import 'dart:io';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import '../services/api_service.dart';
import 'result_screen.dart';

class SubmitClaimScreen extends StatefulWidget {
  final Function(int) onNavigate;
  const SubmitClaimScreen({super.key, required this.onNavigate});

  @override
  State<SubmitClaimScreen> createState() => _SubmitClaimScreenState();
}

class _SubmitClaimScreenState extends State<SubmitClaimScreen> {
  File? _imageFile;
  final TextEditingController _textController = TextEditingController();
  bool  _loading = false;
  String? _error;

  @override
  void dispose() {
    _textController.dispose();
    super.dispose();
  }

  Future<void> _pickImage(ImageSource source) async {
    try {
      final picker = ImagePicker();
      final picked = await picker.pickImage(
        source: source, imageQuality: 85, maxWidth: 1920,
      );
      if (picked != null) setState(() { _imageFile = File(picked.path); _error = null; });
    } catch (e) {
      setState(() => _error = 'Could not pick image. Check permissions.');
    }
  }


  void _showImageSourceSheet() {
    showModalBottomSheet(
      context: context,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (ctx) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text('Select Image Source',
                  style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
              const SizedBox(height: 16),
              ListTile(
                leading: Container(width: 44, height: 44,
                  decoration: BoxDecoration(color: const Color(0xFFEFF6FF), borderRadius: BorderRadius.circular(12)),
                  child: const Icon(Icons.camera_alt_outlined, color: Color(0xFF1D4ED8))),
                title: const Text('Take Photo', style: TextStyle(fontWeight: FontWeight.w600)),
                subtitle: const Text('Use your camera'),
                onTap: () { Navigator.pop(ctx); _pickImage(ImageSource.camera); },
              ),
              ListTile(
                leading: Container(width: 44, height: 44,
                  decoration: BoxDecoration(color: const Color(0xFFF0FDF4), borderRadius: BorderRadius.circular(12)),
                  child: const Icon(Icons.photo_library_outlined, color: Color(0xFF16A34A))),
                title: const Text('Choose from Gallery', style: TextStyle(fontWeight: FontWeight.w600)),
                subtitle: const Text('Pick an existing photo'),
                onTap: () { Navigator.pop(ctx); _pickImage(ImageSource.gallery); },
              ),
              const SizedBox(height: 8),
            ],
          ),
        ),
      ),
    );
  }

  Future<void> _submitClaim() async {
    if (_imageFile == null) { setState(() => _error = 'Please upload a damage photo.'); return; }
    final text = _textController.text.trim();
    if (text.isEmpty) { setState(() => _error = 'Please enter the claim text.'); return; }

    setState(() { _loading = true; _error = null; });

    try {
      final claim = await ApiService.submitClaim(
        _imageFile!,
        text,
      );
      if (mounted) {
        setState(() { _imageFile = null; _textController.clear(); });
        await Navigator.push(context,
          MaterialPageRoute(builder: (_) => ResultScreen(claim: claim)));
        widget.onNavigate(2);
      }
    } catch (e) {
      setState(() => _error = e.toString().replaceAll('Exception: ', ''));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFFF1F5F9),
      body: SafeArea(
        child: CustomScrollView(
          slivers: [
            SliverToBoxAdapter(
              child: Container(
                padding: const EdgeInsets.fromLTRB(20, 24, 20, 20),
                color: const Color(0xFF0F172A),
                child: const Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('Submit Claim', style: TextStyle(fontSize: 22, fontWeight: FontWeight.w800, color: Colors.white)),
                  SizedBox(height: 4),
                  Text('Upload damage photo and claim PDF for analysis',
                      style: TextStyle(fontSize: 13, color: Color(0xFF64748B))),
                ]),
              ),
            ),
            SliverPadding(
              padding: const EdgeInsets.all(20),
              sliver: SliverList(
                delegate: SliverChildListDelegate([

                  // Error
                  if (_error != null) ...[
                    Container(
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(
                        color: const Color(0xFFFEF2F2),
                        borderRadius: BorderRadius.circular(10),
                        border: Border.all(color: const Color(0xFFFECACA)),
                      ),
                      child: Row(children: [
                        const Icon(Icons.error_outline, color: Color(0xFFDC2626), size: 18),
                        const SizedBox(width: 8),
                        Expanded(child: Text(_error!, style: const TextStyle(fontSize: 13, color: Color(0xFFDC2626)))),
                      ]),
                    ),
                    const SizedBox(height: 16),
                  ],

                  // Image upload
                  const Text('Vehicle Damage Photo *',
                      style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: Color(0xFF111827))),
                  const SizedBox(height: 4),
                  const Text('Take or upload a clear photo of the damaged vehicle',
                      style: TextStyle(fontSize: 12, color: Color(0xFF6B7280))),
                  const SizedBox(height: 10),

                  _imageFile == null
                    ? GestureDetector(
                        onTap: _showImageSourceSheet,
                        child: Container(
                          height: 180,
                          decoration: BoxDecoration(
                            color: Colors.white,
                            borderRadius: BorderRadius.circular(14),
                            border: Border.all(color: const Color(0xFFD1D5DB), width: 2),
                          ),
                          child: const Column(mainAxisAlignment: MainAxisAlignment.center, children: [
                            Icon(Icons.add_photo_alternate_outlined, size: 44, color: Color(0xFF9CA3AF)),
                            SizedBox(height: 10),
                            Text('Tap to add photo', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Color(0xFF374151))),
                            SizedBox(height: 4),
                            Text('Camera or Gallery', style: TextStyle(fontSize: 12, color: Color(0xFF9CA3AF))),
                          ]),
                        ),
                      )
                    : Stack(
                        children: [
                          ClipRRect(
                            borderRadius: BorderRadius.circular(14),
                            child: Image.file(_imageFile!, width: double.infinity, height: 200, fit: BoxFit.cover),
                          ),
                          Positioned(top: 10, right: 10,
                            child: GestureDetector(
                              onTap: () => setState(() => _imageFile = null),
                              child: Container(
                                padding: const EdgeInsets.all(6),
                                decoration: BoxDecoration(color: Colors.black.withOpacity(0.6), borderRadius: BorderRadius.circular(20)),
                                child: const Icon(Icons.close, color: Colors.white, size: 18),
                              ),
                            ),
                          ),
                          Positioned(bottom: 10, right: 10,
                            child: GestureDetector(
                              onTap: _showImageSourceSheet,
                              child: Container(
                                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                                decoration: BoxDecoration(color: Colors.black.withOpacity(0.6), borderRadius: BorderRadius.circular(20)),
                                child: const Row(mainAxisSize: MainAxisSize.min, children: [
                                  Icon(Icons.edit, color: Colors.white, size: 14),
                                  SizedBox(width: 4),
                                  Text('Change', style: TextStyle(color: Colors.white, fontSize: 12, fontWeight: FontWeight.w600)),
                                ]),
                              ),
                            ),
                          ),
                        ],
                      ),

                  const SizedBox(height: 24),

                  // Claim text input (text-only flow)
                  const Text('Claim Text *',
                      style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: Color(0xFF111827))),
                  const SizedBox(height: 4),
                  const Text('Paste or type the claim text here (short description of the damage).',
                      style: TextStyle(fontSize: 12, color: Color(0xFF6B7280))),
                  const SizedBox(height: 10),

                  TextFormField(
                    controller: _textController,
                    maxLines: 6,
                    decoration: InputDecoration(
                      hintText: 'E.g. Severe front collision, airbags deployed... ',
                      filled: true,
                      fillColor: Colors.white,
                      border: OutlineInputBorder(borderRadius: BorderRadius.circular(10)),
                    ),
                  ),
                  const SizedBox(height: 16),

                  const SizedBox(height: 16),

                  // Submit button
                  SizedBox(
                    width: double.infinity, height: 54,
                    child: ElevatedButton(
                      onPressed: _loading ? null : _submitClaim,
                      style: ElevatedButton.styleFrom(
                        backgroundColor: const Color(0xFF1D4ED8),
                        foregroundColor: Colors.white,
                        disabledBackgroundColor: const Color(0xFF93C5FD),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                        elevation: 0,
                      ),
                      child: _loading
                        ? const Row(mainAxisAlignment: MainAxisAlignment.center, children: [
                            SizedBox(width: 22, height: 22,
                              child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2.5)),
                            SizedBox(width: 12),
                            Text('Analyzing claim...', style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700)),
                          ])
                        : const Row(mainAxisAlignment: MainAxisAlignment.center, children: [
                            Icon(Icons.search, size: 20),
                            SizedBox(width: 8),
                            Text('Analyze for Fraud', style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700)),
                          ]),
                    ),
                  ),

                  const SizedBox(height: 16),

                  Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: const Color(0xFFF8FAFC),
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(color: const Color(0xFFE2E8F0)),
                    ),
                    child: const Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Icon(Icons.info_outline, size: 16, color: Color(0xFF64748B)),
                      SizedBox(width: 8),
                      Expanded(child: Text(
                        'Our AI system analyzes the damage photo and claim PDF to detect inconsistencies. '
                        'The text is automatically extracted from your PDF.',
                        style: TextStyle(fontSize: 12, color: Color(0xFF64748B), height: 1.5),
                      )),
                    ]),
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