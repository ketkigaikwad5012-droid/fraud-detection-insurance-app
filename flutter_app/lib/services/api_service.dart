import 'dart:convert';
import 'dart:io';
import 'package:http/http.dart' as http;
import '../models/user.dart';
import '../models/claim.dart';

class ApiService {
  // Candidate backend addresses tried in order. For a physical device, use
  // your machine's LAN IP or run `adb reverse tcp:8000 tcp:8000`.
  static const List<String> _baseCandidates = [
    'http://127.0.0.1:8000', // works on emulator when backend runs on host?
    'http://10.0.2.2:8000',   // Android emulator host
  ];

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
        final resp = await http.get(uri).timeout(const Duration(seconds: 5));
        return resp;
      } catch (e) {
        continue;
      }
    }
    throw Exception('Unable to reach backend. Ensure backend is running and reachable from the device.');
  }

  static Future<User> login(String numberPlate, String password) async {
    final response = await _tryPost('/login', headers: {'Content-Type': 'application/json'}, body: jsonEncode({
      'number_plate': numberPlate.trim().toUpperCase(),
      'password': password,
    }));

    if (response.statusCode == 200) return User.fromJson(jsonDecode(response.body));
    try {
      final error = jsonDecode(response.body);
      throw Exception(error['detail'] ?? 'Login failed');
    } catch (_) {
      throw Exception('Login failed: ${response.statusCode}');
    }
  }

  static Future<User> register(String name, String numberPlate, String password) async {
    final response = await _tryPost('/register', headers: {'Content-Type': 'application/json'}, body: jsonEncode({
      'name': name.trim(),
      'number_plate': numberPlate.trim().toUpperCase(),
      'password': password,
    }));

    if (response.statusCode == 200) return User.fromJson(jsonDecode(response.body));
    try {
      final error = jsonDecode(response.body);
      throw Exception(error['detail'] ?? 'Registration failed');
    } catch (_) {
      throw Exception('Registration failed: ${response.statusCode}');
    }
  }

  static Future<Claim> submitClaim(File image, String extractedText) async {
    if (extractedText.trim().isEmpty) throw Exception('Please provide the claim text');
    // Try each base candidate by building a MultipartRequest and sending it.
    for (final base in _baseCandidates) {
      final uri = Uri.parse('$base/submit-claim');
      try {
        final request = http.MultipartRequest('POST', uri);
        request.files.add(await http.MultipartFile.fromPath('image', image.path));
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
    final response = await http.delete(Uri.parse('${_baseCandidates.first}/claims/$id'));
    if (response.statusCode != 200) throw Exception('Failed to delete claim');
  }
}