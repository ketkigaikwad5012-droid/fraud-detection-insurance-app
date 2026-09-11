import 'dart:convert';
import 'dart:io';
import 'package:http/http.dart' as http;
import 'package:flutter/services.dart';
import '../models/user.dart';
import '../models/claim.dart';

class ApiService {
  // Candidate backend addresses tried in order. For a physical device, use
  // your machine's LAN IP or run `adb reverse tcp:8000 tcp:8000`.
  static const List<String> _baseCandidates = [
    'http://127.0.0.1:8000', // works on emulator when backend runs on host?
    'http://10.0.2.2:8000',   // Android emulator host
    'http://192.168.0.105:8000', // This development PC on the local Wi-Fi network
  ];

  static String? _accessToken;
  static const _filePicker = MethodChannel('autoshield/file_picker');
  static User? _currentUser;

  static User? get currentUser => _currentUser;

  static Map<String, String> _headers({bool json = false}) => {
    if (json) 'Content-Type': 'application/json',
    if (_accessToken != null) 'Authorization': 'Bearer $_accessToken',
  };

  // Keep a backward-compatible baseUrl for parts of the app that still use it
  static String get baseUrl => _baseCandidates.first;

  // Attempt a POST against each candidate until one connects (or throw).
  static Future<http.Response> _tryPost(String path, {Map<String, String>? headers, Object? body}) async {
    for (final base in _baseCandidates) {
      final uri = Uri.parse('$base$path');
      try {
        final resp = await http.post(uri, headers: headers, body: body).timeout(const Duration(seconds: 5));
        return resp; // return whatever response arrived (200/400/500) — caller handles status
      } catch (e) {
        // Connection failed — try next base
        continue;
      }
    }
    throw Exception('Unable to reach backend. Ensure backend is running and reachable from the device. Consider using `adb reverse tcp:8000 tcp:8000` or set the correct host IP in ApiService.');
  }

  static Future<http.Response> _tryGet(String path) async {
    for (final base in _baseCandidates) {
      final uri = Uri.parse('$base$path');
      try {
        final resp = await http.get(uri, headers: _headers()).timeout(const Duration(seconds: 5));
        return resp;
      } catch (e) {
        continue;
      }
    }
    throw Exception('Unable to reach backend. Ensure backend is running and reachable from the device.');
  }

  static Future<User> login(String identifier, String password, {String role = 'user'}) async {
    final response = await _tryPost('/login', headers: _headers(json: true), body: jsonEncode({
      'email': identifier.trim().contains('@') ? identifier.trim() : null,
      'name': identifier.trim(),
      'number_plate': identifier.trim().toUpperCase(),
      'password': password,
      'role': role,
    }));

    if (response.statusCode == 200) {
      final user = User.fromJson(jsonDecode(response.body));
      _accessToken = user.accessToken;
      _currentUser = user;
      return user;
    }
    final error = _decodeError(response.body);
    throw Exception(error ?? 'Login failed: ${response.statusCode}');
  }

  static Future<User> register(String name, String? numberPlate, String password, {String? email, String role = 'user'}) async {
    final response = await _tryPost('/register', headers: _headers(json: true), body: jsonEncode({
      'name': name.trim(),
      'number_plate': numberPlate?.trim().isEmpty == true
          ? null
          : numberPlate?.trim().toUpperCase(),
      'password': password,
      'email': email?.trim(),
      'role': role,
    }));

    if (response.statusCode == 200) return User.fromJson(jsonDecode(response.body));
    final error = _decodeError(response.body);
    throw Exception(error ?? 'Registration failed: ${response.statusCode}');
  }

  static String? _decodeError(String body) {
    try {
      final decoded = jsonDecode(body);
      return decoded is Map<String, dynamic> ? decoded['detail']?.toString() : null;
    } on FormatException {
      return null;
    }
  }

  static Future<Claim> submitClaim(File image, String extractedText, {File? document}) async {
    if (extractedText.trim().isEmpty && document == null) {
      throw Exception('Please provide an insurance PDF');
    }
    // Try each base candidate by building a MultipartRequest and sending it.
    for (final base in _baseCandidates) {
      final uri = Uri.parse('$base/submit-claim');
      try {
        final request = http.MultipartRequest('POST', uri);
        request.headers.addAll(_headers());
        request.files.add(await http.MultipartFile.fromPath('image', image.path));
        if (document != null) {
          request.files.add(await http.MultipartFile.fromPath('document', document.path));
        }

        request.fields['extracted_text'] = extractedText;

        final streamed = await request.send().timeout(const Duration(seconds: 20));
        final response = await http.Response.fromStream(streamed);
        if (response.statusCode == 200) return Claim.fromSubmitJson(jsonDecode(response.body));
        throw Exception('Failed to analyze claim: ${response.statusCode}');
      } catch (e) {
        // Connection or timeout — try the next candidate
        continue;
      }
    }
    throw Exception('Failed to analyze claim. Backend unreachable from device. Consider `adb reverse tcp:8000 tcp:8000` or using your host LAN IP.');
  }

  static Future<File?> pickPdf() async {
    final path = await _filePicker.invokeMethod<String>('pickPdf');
    return path == null ? null : File(path);
  }

  static Future<List<Claim>> getClaims() async {
    final response = await _tryGet('/claims');
    if (response.statusCode == 200) {
      final List<dynamic> data = jsonDecode(response.body);
      return data.map((j) => Claim.fromListJson(j)).toList();
    }
    throw Exception('Failed to fetch claims: ${response.statusCode}');
  }

  static Future<Claim> getClaimDetail(int id) async {
    final response = await _tryGet('/claims/$id');
    if (response.statusCode == 200) return Claim.fromDetailJson(jsonDecode(response.body));
    throw Exception('Claim not found: ${response.statusCode}');
  }

  static Future<void> deleteClaim(int id) async {
    final response = await http.delete(Uri.parse('${_baseCandidates.first}/claims/$id'), headers: _headers());
    if (response.statusCode != 200) throw Exception('Failed to delete claim');
  }

  static void logout() {
    _accessToken = null;
    _currentUser = null;
  }

  static Future<void> approveClaim(int id) async {
    final response = await _tryPost('/claims/$id/approve', headers: _headers());
    if (response.statusCode != 200) {
      throw Exception('Failed to approve claim: ${response.statusCode}');
    }

  }

  static Future<void> analyzeClaim(int id) async {
    final response = await _tryPost('/claims/$id/analyze', headers: _headers());
    if (response.statusCode != 200) {
      throw Exception('Failed to analyze claim: ${response.statusCode}');
    }
  }

  static Future<void> rejectClaim(int id, String reason) async {
    final request = http.MultipartRequest(
      'POST',
      Uri.parse('${_baseCandidates.first}/claims/$id/reject'),
    );
    request.headers.addAll(_headers());
    request.fields['reason'] = reason;
    final response = await http.Response.fromStream(await request.send());
    if (response.statusCode != 200) {
      throw Exception('Failed to reject claim: ${response.statusCode}');
    }
  }
}