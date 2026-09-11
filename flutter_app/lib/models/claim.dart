class Claim {
  final int id;
  final DateTime submittedAt;
  final String fraudLabel;
  final int riskScore;
  final String? damageType;
  final String? severity;
  final String? location;
  final String? claimedDamage;
  final String? claimedSeverity;
  final String? claimedLocation;
  final List<String> mismatchReasons;
  final double? similarityScore;
  final String? claimText;
  final String? imageUrl;
  final String? heatmapUrl;
  final String status;
  final String? rejectionReason;
  final DateTime? reviewedAt;
  final String? documentUrl;
  final String? userName;

  const Claim({
    required this.id,
    required this.submittedAt,
    required this.fraudLabel,
    required this.riskScore,
    this.damageType,
    this.severity,
    this.location,
    this.claimedDamage,
    this.claimedSeverity,
    this.claimedLocation,
    this.mismatchReasons = const [],
    this.similarityScore,
    this.claimText,
    this.imageUrl,
    this.heatmapUrl,
    this.status = 'PENDING',
    this.rejectionReason,
    this.reviewedAt,
    this.documentUrl,
    this.userName,
  });

  // GET /claims — list view (fewer fields)
  factory Claim.fromListJson(Map<String, dynamic> json) {
    return Claim(
      id: json['id'],
      submittedAt: DateTime.parse(json['submitted_at']),
      fraudLabel: json['fraud_label'] ?? 'Pending',
      riskScore: (json['risk_score'] as num?)?.toInt() ?? 0,
      damageType: json['damage_type'],
      severity: json['severity'],
      claimedDamage: json['claimed_damage'],
      claimedSeverity: json['claimed_severity'],
      status: json['status'] ?? 'PENDING',
      rejectionReason: json['rejection_reason'],
      reviewedAt: json['reviewed_at'] == null
          ? null
          : DateTime.tryParse(json['reviewed_at']),
      documentUrl: json['document_url'],
      userName: json['user_name'],
    );
  }

  // GET /claims/{id} — full detail
  factory Claim.fromDetailJson(Map<String, dynamic> json) {
    return Claim(
      id: json['id'],
      submittedAt: DateTime.parse(json['submitted_at']),
      fraudLabel: json['fraud_label'] ?? 'Pending',
      riskScore: (json['risk_score'] as num?)?.toInt() ?? 0,
      damageType: json['damage_type'],
      severity: json['severity'],
      location: json['location'],
      claimedDamage: json['claimed_damage'],
      claimedSeverity: json['claimed_severity'],
      claimedLocation: json['claimed_location'],
      mismatchReasons: List<String>.from(json['mismatch_reasons'] ?? []),
      similarityScore: (json['similarity_score'] as num?)?.toDouble(),
      claimText: json['claim_text'],
      imageUrl: json['image_url'],
      heatmapUrl: json['heatmap_url'],
      status: json['status'] ?? 'PENDING',
      rejectionReason: json['rejection_reason'],
      reviewedAt: json['reviewed_at'] == null
          ? null
          : DateTime.tryParse(json['reviewed_at']),
      documentUrl: json['document_url'],
      userName: json['user_name'],
    );
  }

  // POST /submit-claim — response after analysis
  factory Claim.fromSubmitJson(Map<String, dynamic> json) {
    final img = json['image_analysis'] ?? {};
    final txt = json['text_analysis'] ?? {};
    final fraud = json['fraud_result'] ?? {};

    return Claim(
      id: json['claim_id'],
      submittedAt: DateTime.now(),
      fraudLabel: fraud['fraud_label'] ?? 'Unknown',
      riskScore: (fraud['risk_score'] ?? 0) as int,
      damageType: img['damage_type'],
      severity: img['severity'],
      location: img['location'],
      claimedDamage: txt['claimed_damage'],
      claimedSeverity: txt['claimed_severity'],
      claimedLocation: txt['claimed_location'],
      mismatchReasons: List<String>.from(fraud['mismatch_reasons'] ?? []),
      similarityScore: (fraud['similarity_score'] as num?)?.toDouble(),
      imageUrl: img['image_url'],
      heatmapUrl: img['heatmap_url'],
      status: json['status'] ?? 'PENDING',
      rejectionReason: json['rejection_reason'],
      documentUrl: json['document_url'],
      userName: json['user_name'],
    );
  }
}