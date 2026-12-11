import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:jivo_api/jivo_api.dart' show JivoApi;
import 'package:jivo_core/jivo_core.dart';
import 'package:rider_app/features/realtime/data/rider_socket_message.dart';
import 'package:rider_app/features/task/data/api_task_repository.dart';
import 'package:rider_app/features/task/domain/rider_task.dart';
import 'package:rider_app/shared/api/legacy_response_defaults.dart';
import 'package:rider_app/shared/api/safe_mapping.dart';

import '../fixtures/rider_contract_examples.dart';
import '../helpers/canned_http.dart';

const _offer = '/api/v1/rider/offers/current/';

/// [codOfferExample] as a server sends it, with `pay_later` changed
/// ([payLater] null: an older server without the field).
Map<String, Object?> _offerBody({bool? payLater, String type = 'COD'}) {
  final offer = {...codOfferExample['offer']! as Map<String, Object?>}
    ..remove('pay_later')
    ..['payment_type'] = type;
  if (payLater != null) offer['pay_later'] = payLater;
  return {...codOfferExample, 'offer': offer};
}

/// The generated client on the canned network, with the app's interceptor.
JivoApi _apiWithDefaults(CannedAdapter adapter) => JivoApi(
  dio: createJivoDio(
    env: AppEnv(
      flavor: Flavor.dev,
      apiBaseUrl: Uri.parse('http://localhost:8001'),
    ),
    clientInfo: const ClientInfo(
      appName: 'rider',
      appVersion: '1.0.0',
      platform: 'android',
    ),
    httpClientAdapter: adapter,
    logRequests: false,
    interceptors: const [LegacyResponseDefaultsInterceptor()],
  ),
  interceptors: const [],
);

void main() {
  group('pay_later from an older server', () {
    test('fillLegacyDefaults adds false only where payment_type is', () {
      final body = <String, dynamic>{
        'task': <String, dynamic>{'payment_type': 'COD'},
        'results': [
          <String, dynamic>{'payment_type': 'PREPAID', 'pay_later': true},
          <String, dynamic>{'id': 1},
        ],
      };
      fillLegacyDefaults(body);
      expect((body['task'] as Map)['pay_later'], isFalse);
      final rows = body['results'] as List;
      expect((rows[0] as Map)['pay_later'], isTrue, reason: 'never changed');
      expect((rows[1] as Map).containsKey('pay_later'), isFalse);
    });

    test('a REST offer without the field reads as pay_later false', () async {
      final http = CannedAdapter();
      http.answers[_offer] = Canned(200, _offerBody());
      final repo = ApiTaskRepository(_apiWithDefaults(http));
      final offer = (await repo.fetchCurrentOffer())!.offer;
      expect(offer.payLater, isFalse);
      expect(offer.paymentType, PaymentType.cod);
    });

    test('pay_later true and an unknown payment type map through', () async {
      final http = CannedAdapter();
      http.answers[_offer] = Canned(
        200,
        _offerBody(payLater: true, type: 'PREPAID'),
      );
      final repo = ApiTaskRepository(_apiWithDefaults(http));
      expect((await repo.fetchCurrentOffer())!.offer.payLater, isTrue);

      http.answers[_offer] = Canned(200, _offerBody(type: 'SOMETHING_NEW'));
      expect(
        (await repo.fetchCurrentOffer())!.offer.paymentType,
        PaymentType.unknown,
      );
    });

    test('a socket offer.new without the field still shows', () {
      final body = _offerBody()['offer'];
      final message = parseRiderSocketMessage({
        'type': 'offer.new',
        'data': body,
        'sent_at': '2026-11-10T09:30:00Z',
      });
      expect(message, isA<SocketOfferNew>());
      expect((message as SocketOfferNew).received.offer.payLater, isFalse);
    });
  });

  group('safe mapping', () {
    test('wireEnumOf: an unknown value is an ApiError, not a StateError', () {
      expect(wireEnumOf(['A', 'B'], 'B', wireOf: (v) => v), 'B');
      expect(
        () => wireEnumOf(['A', 'B'], 'C', wireOf: (v) => v),
        throwsA(
          isA<ApiError>().having((e) => e.code, 'code', ApiErrorCode.unknown),
        ),
      );
    });

    test('mapRows skips a row that cannot be read, keeps the rest', () {
      final rows = mapRows<String, int>(['1', 'x', '3'], int.parse);
      expect(rows, [1, 3]);
    });
  });

  test('the interceptor leaves non-rider paths alone', () {
    final data = <String, dynamic>{'payment_type': 'COD'};
    const LegacyResponseDefaultsInterceptor().onResponse(
      Response<dynamic>(
        requestOptions: RequestOptions(path: '/api/v1/orders/1/'),
        data: data,
      ),
      ResponseInterceptorHandler(),
    );
    expect(data.containsKey('pay_later'), isFalse);
  });
}
