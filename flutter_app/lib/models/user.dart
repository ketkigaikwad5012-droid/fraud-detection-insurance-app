class User {
  final int userId;
  final String name;
  final String numberPlate;

  const User({
    required this.userId,
    required this.name,
    required this.numberPlate,
  });

  factory User.fromJson(Map<String, dynamic> json) {
    return User(
      userId: json['user_id'],
      name: json['name'],
      numberPlate: json['number_plate'],
    );
  }
}