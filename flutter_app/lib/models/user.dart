class User {
  final int userId;
  final String name;
  final String? email;
  final String numberPlate;
  final String role;
  final String? accessToken;

  const User({
    required this.userId,
    required this.name,
    this.email,
    required this.numberPlate,
    this.role = 'user',
    this.accessToken,
  });

  factory User.fromJson(Map<String, dynamic> json) {
    return User(
      userId: json['user_id'],
      name: json['name'],
      email: json['email'],
      numberPlate: json['number_plate'] ?? '',
      role: json['role'] ?? 'user',
      accessToken: json['access_token'],
    );
  }

  bool get isCompany => role == 'company';
}