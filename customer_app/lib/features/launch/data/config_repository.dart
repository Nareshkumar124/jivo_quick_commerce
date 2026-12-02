import 'package:dio/dio.dart';
import 'package:jivo_api/jivo_api.dart' show AppConfig, HomeTexts, JivoApi;
import 'package:jivo_core/jivo_core.dart';

import '../domain/launch_config.dart';

abstract interface class ConfigRepository {
  /// Throws [ApiError].
  Future<LaunchConfig> fetch();
}

class ApiConfigRepository implements ConfigRepository {
  const ApiConfigRepository(this._api);

  final JivoApi _api;

  @override
  Future<LaunchConfig> fetch() async {
    try {
      final config = await _load();
      final store = config.storeUrl;
      return LaunchConfig(
        minSupportedVersion: config.minSupportedVersion,
        latestVersion: config.latestVersion,
        storeUrl: store == null || store.isEmpty ? null : Uri.tryParse(store),
        maintenance: config.maintenance,
        maintenanceMessage: config.maintenanceMessage.isEmpty
            ? null
            : config.maintenanceMessage,
        termsVersion: config.termsVersion,
        policies: PolicyLinks(
          terms: Uri.parse(config.policyUrls.terms),
          privacy: Uri.parse(config.policyUrls.privacy),
          refund: Uri.parse(config.policyUrls.refund),
        ),
        otpLength: config.otp.length,
        resendAfterSeconds: config.otp.resendAfterSeconds,
        supportPhone: config.support.phone.trim().isEmpty
            ? null
            : config.support.phone.trim(),
        supportEmail: config.support.email.trim().isEmpty
            ? null
            : config.support.email.trim(),
        home: _homeCopy(config.home),
      );
    } on DioException catch (e) {
      throw ApiError.fromDioException(e);
    }
  }

  /// The generated client requires `home`; a server without it (older
  /// deploy) or with a broken one must still start the app: parse again
  /// with an all-null `home` (the app's own texts).
  Future<AppConfig> _load() async {
    try {
      return (await _api.getConfigApi().configApp()).data!;
    } on DioException catch (e) {
      final data = e.response?.data;
      if (e.type != DioExceptionType.unknown || data is! Map<String, dynamic>) {
        rethrow;
      }
      try {
        return AppConfig.fromJson({...data, 'home': _emptyHome});
      } catch (_) {
        throw e;
      }
    }
  }

  static const _emptyHome = <String, Object?>{
    'headline': null,
    'search_hint': null,
    'refer_eyebrow': null,
    'refer_title': null,
    'refer_subtitle': null,
    'refer_button': null,
    'your_usual_label': null,
    'all_products_title': null,
    'trust_delivery': null,
    'trust_tracking': null,
    'trust_cod': null,
  };

  static HomeCopy _homeCopy(HomeTexts home) => HomeCopy(
    headline: HomeCopy.clean(home.headline),
    searchHint: HomeCopy.clean(home.searchHint),
    referEyebrow: HomeCopy.clean(home.referEyebrow),
    referTitle: HomeCopy.clean(home.referTitle),
    referSubtitle: HomeCopy.clean(home.referSubtitle),
    referButton: HomeCopy.clean(home.referButton),
    yourUsualLabel: HomeCopy.clean(home.yourUsualLabel),
    allProductsTitle: HomeCopy.clean(home.allProductsTitle),
    trustDelivery: HomeCopy.clean(home.trustDelivery),
    trustTracking: HomeCopy.clean(home.trustTracking),
    trustCod: HomeCopy.clean(home.trustCod),
  );
}

/// TODO(api): used with `--dart-define=FAKE_API=true` and in tests.
class FakeConfigRepository implements ConfigRepository {
  FakeConfigRepository({LaunchConfig? config, this.failWith})
    : config = config ?? sample;

  LaunchConfig config;
  ApiError? failWith;
  int calls = 0;

  static final sample = LaunchConfig(
    maintenance: false,
    termsVersion: '2026-11-01',
    policies: PolicyLinks(
      terms: Uri.parse('https://jivo.in/terms'),
      privacy: Uri.parse('https://jivo.in/privacy'),
      refund: Uri.parse('https://jivo.in/refund'),
    ),
    minSupportedVersion: '1.0.0',
    latestVersion: '1.0.0',
    supportPhone: '+919910557187',
    supportEmail: 'info@jivo.in',
  );

  @override
  Future<LaunchConfig> fetch() async {
    calls++;
    final error = failWith;
    if (error != null) throw error;
    return config;
  }
}
