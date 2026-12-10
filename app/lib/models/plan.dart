// Typed models for the /plan, /health API.

double _d(dynamic v) => v is num ? v.toDouble() : double.tryParse('$v') ?? 0;
List<String> _strings(dynamic v) =>
    v is List ? v.map((e) => e.toString()).toList() : const [];

class PlanRequest {
  final double targetCalories;
  final double targetProtein;
  final double maxBudget;
  final List<String> exclusions;
  final String engine;

  const PlanRequest({
    required this.targetCalories,
    required this.targetProtein,
    required this.maxBudget,
    this.exclusions = const [],
    this.engine = 'auto',
  });

  factory PlanRequest.fromJson(Map<String, dynamic> j) => PlanRequest(
    targetCalories: _d(j['target_calories']),
    targetProtein: _d(j['target_protein']),
    maxBudget: _d(j['max_budget']),
    exclusions: _strings(j['exclusions']),
    engine: (j['engine'] ?? 'auto').toString(),
  );

  Map<String, dynamic> toJson() => {
    'target_calories': targetCalories,
    'target_protein': targetProtein,
    'max_budget': maxBudget,
    'exclusions': exclusions,
    'engine': engine,
  };

  PlanRequest copyWith({String? engine}) => PlanRequest(
    targetCalories: targetCalories,
    targetProtein: targetProtein,
    maxBudget: maxBudget,
    exclusions: exclusions,
    engine: engine ?? this.engine,
  );
}

class MealItem {
  final String id;
  final String name;
  final double grams;
  final double calories;
  final double protein;
  final double fat;
  final double carb;
  final double cost;

  const MealItem({
    required this.id,
    required this.name,
    required this.grams,
    required this.calories,
    required this.protein,
    required this.fat,
    required this.carb,
    required this.cost,
  });

  factory MealItem.fromJson(Map<String, dynamic> j) => MealItem(
    id: (j['id'] ?? '').toString(),
    name: (j['name'] ?? j['id'] ?? '').toString(),
    grams: _d(j['grams']),
    calories: _d(j['calories']),
    protein: _d(j['protein']),
    fat: _d(j['fat']),
    carb: _d(j['carb']),
    cost: _d(j['cost']),
  );
}

class Totals {
  final double calories;
  final double protein;
  final double fat;
  final double carb;
  final double cost;

  const Totals({
    required this.calories,
    required this.protein,
    required this.fat,
    required this.carb,
    required this.cost,
  });

  factory Totals.fromJson(Map<String, dynamic> j) => Totals(
    calories: _d(j['calories']),
    protein: _d(j['protein']),
    fat: _d(j['fat']),
    carb: _d(j['carb']),
    cost: _d(j['cost']),
  );
}

class Verification {
  final String stage;
  final double reward;
  final bool withinBudget;
  final bool withinCalories;
  final bool withinProtein;
  final bool diverse;
  final List<String> exclusionHits;
  final List<String> unresolvedExclusions;
  final List<String> violations;

  const Verification({
    required this.stage,
    required this.reward,
    required this.withinBudget,
    required this.withinCalories,
    required this.withinProtein,
    required this.diverse,
    this.exclusionHits = const [],
    this.unresolvedExclusions = const [],
    this.violations = const [],
  });

  bool get noExclusionHits => exclusionHits.isEmpty;
  bool get allPassed =>
      stage == 'ok' &&
      withinBudget &&
      withinCalories &&
      withinProtein &&
      noExclusionHits;

  factory Verification.fromJson(Map<String, dynamic> j) => Verification(
    stage: (j['stage'] ?? '').toString(),
    reward: _d(j['reward']),
    withinBudget: j['within_budget'] == true,
    withinCalories: j['within_calories'] == true,
    withinProtein: j['within_protein'] == true,
    diverse: j['diverse'] == true,
    exclusionHits: _strings(j['exclusion_hits']),
    unresolvedExclusions: _strings(j['unresolved_exclusions']),
    violations: _strings(j['violations']),
  );
}

class PlanResponse {
  static const mealOrder = ['breakfast', 'lunch', 'dinner', 'snack'];

  final PlanRequest request;
  final String engine;
  final String? note;
  final int latencyMs;
  final Map<String, List<MealItem>> meals;
  final Totals totals;
  final Verification verification;

  const PlanResponse({
    required this.request,
    required this.engine,
    required this.note,
    required this.latencyMs,
    required this.meals,
    required this.totals,
    required this.verification,
  });

  List<MealItem> meal(String key) => meals[key] ?? const [];

  factory PlanResponse.fromJson(Map<String, dynamic> j) {
    final rawMeals = j['meals'];
    final meals = <String, List<MealItem>>{};
    if (rawMeals is Map) {
      rawMeals.forEach((k, v) {
        meals[k.toString()] = v is List
            ? v
                  .whereType<Map>()
                  .map((e) => MealItem.fromJson(Map<String, dynamic>.from(e)))
                  .toList()
            : <MealItem>[];
      });
    }
    final note = j['note'];
    return PlanResponse(
      request: PlanRequest.fromJson(
        Map<String, dynamic>.from(j['request'] as Map? ?? const {}),
      ),
      engine: (j['engine'] ?? '').toString(),
      note: note == null || note.toString().trim().isEmpty
          ? null
          : note.toString(),
      latencyMs: _d(j['latency_ms']).round(),
      meals: meals,
      totals: Totals.fromJson(
        Map<String, dynamic>.from(j['totals'] as Map? ?? const {}),
      ),
      verification: Verification.fromJson(
        Map<String, dynamic>.from(j['verification'] as Map? ?? const {}),
      ),
    );
  }
}

class HealthStatus {
  final String status;
  final bool modelConfigured;
  final int foods;

  const HealthStatus({
    required this.status,
    required this.modelConfigured,
    required this.foods,
  });

  bool get ok => status == 'ok';

  factory HealthStatus.fromJson(Map<String, dynamic> j) => HealthStatus(
    status: (j['status'] ?? '').toString(),
    modelConfigured: j['model_configured'] == true,
    foods: _d(j['foods']).round(),
  );
}
