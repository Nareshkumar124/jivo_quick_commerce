import 'package:customer_app/features/launch/data/config_repository.dart';
import 'package:customer_app/features/launch/domain/launch_config.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:jivo_core/jivo_core.dart' show ApiError;

import '../../helpers/fake_http.dart';

/// `GET /config/app/` → `LaunchConfig`: the support contacts.
void main() {
  Map<String, Object?> configJson({
    required String phone,
    required String email,
  }) => {
    'min_supported_version': '1.0.0',
    'latest_version': '1.0.0',
    'store_url': null,
    'maintenance': false,
    'maintenance_message': '',
    'support': {'phone': phone, 'email': email},
    'policy_urls': {
      'terms': 'https://jivo.in/terms',
      'privacy': 'https://jivo.in/privacy',
      'refund': 'https://jivo.in/refund',
    },
    'terms_version': '2026-11-01',
    'otp': {'length': 6, 'resend_after_seconds': 30},
    'rider_location': {
      'active_interval_seconds': 10,
      'idle_interval_seconds': 60,
      'active_sample_seconds': 5,
      'idle_sample_seconds': 30,
      'max_batch': 20,
    },
    'feature_flags': <String, bool>{},
  };

  test('maps support phone and email (trimmed)', () async {
    final http = FakeHttp(
      (_) =>
          (200, configJson(phone: ' +919910557187 ', email: ' info@jivo.in ')),
    );
    final config = await ApiConfigRepository(http.api()).fetch();
    expect(http.requests.single.uri.path, '/api/v1/config/app/');
    expect(config.supportPhone, '+919910557187');
    expect(config.supportEmail, 'info@jivo.in');
  });

  test('an empty support email or phone is null', () async {
    final http = FakeHttp((_) => (200, configJson(phone: '', email: '  ')));
    final config = await ApiConfigRepository(http.api()).fetch();
    expect(config.supportPhone, isNull);
    expect(config.supportEmail, isNull);
  });

  Map<String, Object?> withHome(Map<String, Object?> home) => {
    ...configJson(phone: '', email: ''),
    'home': {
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
      ...home,
    },
  };

  test('maps the home texts; blank is null (app text)', () async {
    final http = FakeHttp(
      (_) => (
        200,
        withHome({
          'headline': ' Fresh oil at home ',
          'search_hint': 'Search oils',
          'refer_title': '   ',
          'trust_cod': 'Pay on delivery',
          'all_products_title': '',
        }),
      ),
    );
    final home = (await ApiConfigRepository(http.api()).fetch()).home;
    expect(home.headline, 'Fresh oil at home');
    expect(home.searchHint, 'Search oils');
    expect(home.referTitle, isNull);
    expect(home.allProductsTitle, isNull);
    expect(home.trustCod, 'Pay on delivery');
    expect(home.trustTracking, isNull);
  });

  test('all-null home texts are the app texts', () async {
    final http = FakeHttp((_) => (200, withHome({})));
    final config = await ApiConfigRepository(http.api()).fetch();
    expect(config.home, const HomeCopy());
  });

  test('a config without home (older server) still loads', () async {
    final http = FakeHttp((_) => (200, configJson(phone: '', email: '')));
    final config = await ApiConfigRepository(http.api()).fetch();
    expect(config.home, const HomeCopy());
    expect(config.termsVersion, '2026-11-01');
  });

  test('a broken home is ignored, the rest of the config loads', () async {
    final http = FakeHttp(
      (_) => (200, {...configJson(phone: '', email: ''), 'home': 'oops'}),
    );
    final config = await ApiConfigRepository(http.api()).fetch();
    expect(config.home, const HomeCopy());
  });

  test('a config broken elsewhere is still an error', () async {
    final http = FakeHttp(
      (_) => (200, {...withHome({}), 'terms_version': null}),
    );
    await expectLater(
      ApiConfigRepository(http.api()).fetch(),
      throwsA(isA<ApiError>()),
    );
  });
}
