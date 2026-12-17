import 'package:customer_app/app/bootstrap.dart';
import 'package:customer_app/app/launch_state.dart';
import 'package:customer_app/app/providers.dart';
import 'package:customer_app/app/redirect.dart';
import 'package:customer_app/app/repositories.dart';
import 'package:customer_app/features/home/presentation/home_screen.dart';
import 'package:customer_app/features/referral/data/install_referrer.dart';
import 'package:customer_app/features/referral/data/referral_repository.dart';
import 'package:customer_app/features/referral/domain/referral.dart';
import 'package:customer_app/features/referral/domain/referral_link.dart';
import 'package:customer_app/features/referral/presentation/referral_link_controller.dart';
import 'package:customer_app/features/referral/presentation/referral_screen.dart';
import 'package:customer_app/shared/share/share_sheet.dart';
import 'package:customer_app/shared/storage/app_flags.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../app/stale_user_state_test.dart' show containerOf;
import '../../helpers/test_app.dart';
import '../../helpers/widget_harness.dart';
import '../checkout/checkout_flow_test.dart' show tallView;

const _pending = AppFlags.pendingReferralCodeKey;

/// User 1 signed in, for screens pumped without the app.
class _SignedInAsUser1 extends SignedInUserId {
  @override
  int? build() => 1;
}

void main() {
  setUpAll(initializeFormatting);

  group('parsing', () {
    test('install referrer: jivo_ref, among other params, encoded once', () {
      expect(referralCodeFromInstallReferrer('jivo_ref=K7M2PQ'), 'K7M2PQ');
      expect(referralCodeFromInstallReferrer('jivo_ref=k7m2pq'), 'K7M2PQ');
      expect(
        referralCodeFromInstallReferrer(
          'utm_source=whatsapp&jivo_ref=AB3K7P&utm_medium=share',
        ),
        'AB3K7P',
      );
      expect(referralCodeFromInstallReferrer('jivo_ref%3DAB3K7P'), 'AB3K7P');
    });

    test('install referrer: organic, empty or malformed gives nothing', () {
      expect(
        referralCodeFromInstallReferrer(
          'utm_source=google-play&utm_medium=organic',
        ),
        isNull,
      );
      expect(referralCodeFromInstallReferrer(null), isNull);
      expect(referralCodeFromInstallReferrer(''), isNull);
      expect(referralCodeFromInstallReferrer('jivo_ref='), isNull);
      expect(referralCodeFromInstallReferrer('jivo_ref=AB-3K'), isNull);
      expect(referralCodeFromInstallReferrer('jivo_ref=ABCDEFGHIJKLM'), isNull);
      expect(referralCodeFromInstallReferrer('%E0%A4%A'), isNull);
    });

    test('link: /r/<CODE> with any host, trailing slash, any case', () {
      expect(
        referralCodeFromLink(Uri.parse('https://quick.jivo.in/r/K7M2PQ')),
        'K7M2PQ',
      );
      expect(referralCodeFromLink(Uri.parse('/r/k7m2pq/')), 'K7M2PQ');
      expect(
        referralCodeFromLink(Uri.parse('https://jqc.jivo.in/r/AB3K7P?x=1')),
        'AB3K7P',
      );
    });

    test('link: other paths and malformed codes give nothing', () {
      expect(referralCodeFromLink(Uri.parse('/r/')), isNull);
      expect(referralCodeFromLink(Uri.parse('/r/AB')), isNull);
      expect(referralCodeFromLink(Uri.parse('/r/K7M2PQ/extra')), isNull);
      expect(referralCodeFromLink(Uri.parse('/product/r')), isNull);
      expect(referralCodeFromLink(Uri.parse('/home')), isNull);
      expect(referralCodeFromLink(Uri.parse('/r/%3Cscript%3E')), isNull);
    });

    test('clipboard: only 6 to 12 letters and digits', () {
      expect(referralCodeFromClipboard(' k7m2pq \n'), 'K7M2PQ');
      expect(referralCodeFromClipboard('AB3K7P'), 'AB3K7P');
      expect(referralCodeFromClipboard('ABC12'), isNull);
      expect(referralCodeFromClipboard('ABCDEFGHIJ123'), isNull);
      expect(referralCodeFromClipboard('https://quick.jivo.in/r/K7'), isNull);
      expect(referralCodeFromClipboard('Hello there'), isNull);
      expect(referralCodeFromClipboard(null), isNull);
    });
  });

  group('install referrer, read once', () {
    Future<(ProviderContainer, FakeInstallReferrerSource)> setUpContainer({
      Map<String, Object> prefs = const {},
      String? referrer,
      Object? error,
    }) async {
      SharedPreferences.setMockInitialValues(prefs);
      final shared = await SharedPreferences.getInstance();
      final source = FakeInstallReferrerSource(referrer, error);
      final container = ProviderContainer(
        overrides: [
          sharedPreferencesProvider.overrideWithValue(shared),
          installReferrerSourceProvider.overrideWithValue(source),
          analyticsProvider.overrideWithValue(const NoopAnalyticsClient()),
        ],
      );
      addTearDown(container.dispose);
      return (container, source);
    }

    test('keeps the jivo_ref code and never reads again', () async {
      final (container, source) = await setUpContainer(
        referrer: 'jivo_ref=AB3K7P',
      );
      final coordinator = ReferralLinkCoordinator(_RefOf(container).ref);
      await coordinator.readInstallReferrer();
      expect(container.read(pendingReferralCodeProvider), 'AB3K7P');
      final prefs = container.read(sharedPreferencesProvider);
      expect(prefs.getString(_pending), 'AB3K7P');
      expect(prefs.getBool(AppFlags.installReferrerCheckedKey), isTrue);

      // Applied and cleared later: a new start does not bring it back.
      await container.read(pendingReferralCodeProvider.notifier).clear();
      await coordinator.readInstallReferrer();
      expect(source.reads, 1);
      expect(container.read(pendingReferralCodeProvider), isNull);
    });

    test('an organic install keeps nothing, and is not read again', () async {
      final (container, source) = await setUpContainer(
        referrer: 'utm_source=google-play&utm_medium=organic',
      );
      final coordinator = ReferralLinkCoordinator(_RefOf(container).ref);
      await coordinator.readInstallReferrer();
      await coordinator.readInstallReferrer();
      expect(source.reads, 1);
      expect(container.read(pendingReferralCodeProvider), isNull);
    });

    test('never replaces a code from a tapped link', () async {
      final (container, _) = await setUpContainer(
        prefs: {_pending: 'JIVO90'},
        referrer: 'jivo_ref=AB3K7P',
      );
      await ReferralLinkCoordinator(_RefOf(container).ref)
          .readInstallReferrer();
      expect(container.read(pendingReferralCodeProvider), 'JIVO90');
    });

    test('a failed read is retried on later starts, three at most', () async {
      final (container, source) = await setUpContainer(
        error: PlatformException(code: 'SERVICE_UNAVAILABLE'),
      );
      final coordinator = ReferralLinkCoordinator(_RefOf(container).ref);
      for (var i = 0; i < 5; i++) {
        await coordinator.readInstallReferrer();
      }
      expect(source.reads, AppFlags.maxInstallReferrerAttempts);
      expect(container.read(pendingReferralCodeProvider), isNull);
    });
  });

  group('auto-apply after sign-in', () {
    Finder notice() => find.byKey(const Key('referral-link-notice'));

    testWidgets('applies a kept code once and says so', (tester) async {
      final app = TestApp(tokens: signedInTokens)
        ..initialPrefs = {_pending: 'AB3K7P'};
      await app.pump(tester);

      expect(app.referral.applied, ['AB3K7P']);
      expect(
        find.text(
          'Code AB3K7P added. You and your friend will each get ₹90 off '
          'after your first delivery.',
        ),
        findsOneWidget,
      );
      final container = containerOf(tester);
      expect(container.read(pendingReferralCodeProvider), isNull);
      expect(
        container.read(sharedPreferencesProvider).getString(_pending),
        isNull,
      );

      // Later sign-in changes never send it again.
      await container.read(referralLinkCoordinatorProvider).maybeApply();
      await tester.pumpAndSettle();
      expect(app.referral.applied, ['AB3K7P']);
    });

    testWidgets('free-carton reward wording', (tester) async {
      final app = TestApp(tokens: signedInTokens)
        ..initialPrefs = {_pending: 'AB3K7P'};
      app.referral.rewardType = ReferralRewardType.freeCarton;
      await app.pump(tester);
      expect(
        find.text(
          'Code AB3K7P added. You and your friend will each get 2 free '
          'cartons after your first delivery.',
        ),
        findsOneWidget,
      );
    });

    testWidgets('already referred: dropped without a request or message', (
      tester,
    ) async {
      final app = TestApp(tokens: signedInTokens)
        ..initialPrefs = {_pending: 'AB3K7P'};
      app.referral.referredBy = ReferredBy(
        codeMasked: 'JI**90',
        status: ReferralStatus.pending,
        appliedAt: DateTime.utc(2026, 12, 1),
      );
      await app.pump(tester);
      expect(app.referral.applied, isEmpty);
      expect(notice(), findsNothing);
      expect(containerOf(tester).read(pendingReferralCodeProvider), isNull);
    });

    testWidgets('ordered before: dropped without a request', (tester) async {
      final app = TestApp(tokens: signedInTokens)
        ..initialPrefs = {_pending: 'AB3K7P'};
      app.referral.hasOrders = true;
      await app.pump(tester);
      expect(app.referral.applied, isEmpty);
      expect(notice(), findsNothing);
      expect(containerOf(tester).read(pendingReferralCodeProvider), isNull);
    });

    testWidgets('their own code: dropped without a request', (tester) async {
      final app = TestApp(tokens: signedInTokens)
        ..initialPrefs = {_pending: 'K7M2PQ'};
      await app.pump(tester);
      expect(app.referral.applied, isEmpty);
      expect(notice(), findsNothing);
    });

    testWidgets('an unknown code: dropped, with a friendly message', (
      tester,
    ) async {
      final app = TestApp(tokens: signedInTokens)
        ..initialPrefs = {_pending: 'ZZZZ99'};
      await app.pump(tester);
      expect(app.referral.applied, ['ZZZZ99']);
      expect(
        find.text(
          "The invite code ZZZZ99 didn't work. You can enter another code in "
          'Refer & earn.',
        ),
        findsOneWidget,
      );
      expect(containerOf(tester).read(pendingReferralCodeProvider), isNull);
    });

    testWidgets('a refusal like already-applied is silent', (tester) async {
      final app = TestApp(tokens: signedInTokens)
        ..initialPrefs = {_pending: 'AB3K7P'};
      app.referral.applyError = const ApiError(
        code: ApiErrorCode.referralAlreadyApplied,
        statusCode: 422,
      );
      await app.pump(tester);
      expect(app.referral.applied, ['AB3K7P']);
      expect(notice(), findsNothing);
      expect(containerOf(tester).read(pendingReferralCodeProvider), isNull);
    });

    testWidgets('a network error keeps the code for the referral screen', (
      tester,
    ) async {
      tallView(tester);
      final app = TestApp(tokens: signedInTokens)
        ..initialPrefs = {_pending: 'AB3K7P'};
      app.referral.applyError = const ApiError(code: ApiErrorCode.network);
      await app.pump(tester);
      expect(app.referral.applied, ['AB3K7P']);
      expect(notice(), findsNothing);
      final container = containerOf(tester);
      expect(container.read(pendingReferralCodeProvider), 'AB3K7P');

      // Not retried in this run, but the field is filled in.
      await container.read(referralLinkCoordinatorProvider).maybeApply();
      expect(app.referral.applied, ['AB3K7P']);
      GoRouter.of(tester.element(find.byType(HomeScreen)))
          .push(Routes.referral);
      await tester.pumpAndSettle();
      final field = tester.widget<TextField>(
        find.byKey(ReferralScreen.codeFieldKey),
      );
      expect(field.controller!.text, 'AB3K7P');
    });

    testWidgets('signed out: waits for the sign-in', (tester) async {
      final app = TestApp()..initialPrefs = {_pending: 'AB3K7P'};
      await app.pump(tester);
      expect(app.referral.applied, isEmpty);
      expect(containerOf(tester).read(pendingReferralCodeProvider), 'AB3K7P');
    });

    testWidgets('install referrer on first start, then applied', (
      tester,
    ) async {
      final app = TestApp(tokens: signedInTokens);
      app.installReferrer.referrer = 'jivo_ref=ab3k7p';
      await app.pump(tester);
      expect(app.installReferrer.reads, 1);
      expect(app.referral.applied, ['AB3K7P']);
      expect(notice(), findsOneWidget);
    });
  });

  group('app link /r/<CODE>', () {
    testWidgets('keeps the code, opens Home and applies it', (tester) async {
      final app = TestApp(tokens: signedInTokens);
      await app.pump(tester);
      final router = GoRouter.of(tester.element(find.byType(HomeScreen)));
      router.go('/r/ab3k7p');
      await tester.pumpAndSettle();

      expect(find.byType(HomeScreen), findsOneWidget);
      expect(app.referral.applied, ['AB3K7P']);
      expect(find.byKey(const Key('referral-link-notice')), findsOneWidget);
    });

    testWidgets('signed out: kept until after login', (tester) async {
      final app = TestApp();
      await app.pump(tester);
      final router = GoRouter.of(tester.element(find.byType(Navigator).first));
      router.go('/r/AB3K7P');
      await tester.pumpAndSettle();
      expect(containerOf(tester).read(pendingReferralCodeProvider), 'AB3K7P');
      expect(app.referral.applied, isEmpty);
    });

    testWidgets('a malformed code keeps nothing', (tester) async {
      final app = TestApp(tokens: signedInTokens);
      await app.pump(tester);
      final router = GoRouter.of(tester.element(find.byType(HomeScreen)));
      router.go('/r/AB');
      await tester.pumpAndSettle();
      expect(containerOf(tester).read(pendingReferralCodeProvider), isNull);
      expect(app.referral.applied, isEmpty);
    });
  });

  group('referral screen: link, share and paste', () {
    Future<(List<String>, FakeShareSheet)> pump(
      WidgetTester tester, {
      FakeShareSheet? sheet,
      String? clipboardText,
    }) async {
      tallView(tester);
      final share = sheet ?? FakeShareSheet();
      final copied = <String>[];
      final messenger = tester.binding.defaultBinaryMessenger;
      messenger.setMockMethodCallHandler(SystemChannels.platform, (call) async {
        if (call.method == 'Clipboard.setData') {
          copied.add((call.arguments as Map)['text'] as String);
        }
        if (call.method == 'Clipboard.getData') {
          return clipboardText == null ? null : {'text': clipboardText};
        }
        return null;
      });
      addTearDown(
        () => messenger.setMockMethodCallHandler(SystemChannels.platform, null),
      );
      SharedPreferences.setMockInitialValues({});
      final prefs = await SharedPreferences.getInstance();
      await tester.pumpWidget(
        harness(
          const ReferralScreen(),
          overrides: [
            referralRepositoryProvider.overrideWithValue(
              FakeReferralRepository(),
            ),
            signedInUserIdProvider.overrideWith(_SignedInAsUser1.new),
            analyticsProvider.overrideWithValue(const NoopAnalyticsClient()),
            sharedPreferencesProvider.overrideWithValue(prefs),
            shareSheetProvider.overrideWithValue(share),
          ],
        ),
      );
      await tester.pumpAndSettle();
      return (copied, share);
    }

    testWidgets('shows the link; Copy link copies it', (tester) async {
      final (copied, _) = await pump(tester);
      expect(find.text('https://quick.jivo.in/r/K7M2PQ'), findsOneWidget);
      expect(
        find.bySemanticsLabel(
          'Your invite link: https://quick.jivo.in/r/K7M2PQ',
        ),
        findsOneWidget,
      );
      await tester.tap(find.byKey(const Key('referral-copy-link')));
      await tester.pumpAndSettle();
      expect(copied.last, 'https://quick.jivo.in/r/K7M2PQ');
      expect(find.text('Link copied'), findsOneWidget);
      // Copy code is still there.
      await tester.tap(find.byKey(const Key('referral-copy')));
      await tester.pumpAndSettle();
      expect(copied.last, 'K7M2PQ');
    });

    testWidgets('Share link opens the share sheet with the server message', (
      tester,
    ) async {
      final (copied, sheet) = await pump(tester);
      expect(find.text('Share link'), findsOneWidget);
      await tester.tap(find.byKey(const Key('referral-share')));
      await tester.pumpAndSettle();
      expect(sheet.shared, [
        'Use my code K7M2PQ on the Jivo app and we both get ₹90 off. '
            'https://quick.jivo.in/r/K7M2PQ',
      ]);
      expect(copied, isEmpty);
    });

    testWidgets('no share sheet: the message is copied instead', (
      tester,
    ) async {
      final (copied, _) = await pump(
        tester,
        sheet: FakeShareSheet(error: MissingPluginException()),
      );
      await tester.tap(find.byKey(const Key('referral-share')));
      await tester.pumpAndSettle();
      expect(copied.last, endsWith('https://quick.jivo.in/r/K7M2PQ'));
      expect(
        find.text(
          'Invite message copied. Paste it in WhatsApp or SMS to send it.',
        ),
        findsOneWidget,
      );
    });

    testWidgets('Paste code fills a code-shaped clipboard text', (
      tester,
    ) async {
      await pump(tester, clipboardText: ' ab3k7p ');
      await tester.tap(find.byKey(const Key('referral-paste')));
      await tester.pumpAndSettle();
      final field = tester.widget<TextField>(
        find.byKey(ReferralScreen.codeFieldKey),
      );
      expect(field.controller!.text, 'AB3K7P');
      // Hidden once the field has text.
      expect(find.byKey(const Key('referral-paste')), findsNothing);
    });

    testWidgets('Paste code with no code in the clipboard says so', (
      tester,
    ) async {
      await pump(tester, clipboardText: 'see you at 5');
      await tester.tap(find.byKey(const Key('referral-paste')));
      await tester.pumpAndSettle();
      final field = tester.widget<TextField>(
        find.byKey(ReferralScreen.codeFieldKey),
      );
      expect(field.controller!.text, isEmpty);
      expect(
        find.text("No referral code to paste. Copy your friend's code first."),
        findsOneWidget,
      );
    });
  });
}

/// A [Ref] from a container (unit tests of [ReferralLinkCoordinator]).
class _RefOf {
  _RefOf(ProviderContainer container) : ref = container.read(_refProvider);

  final Ref ref;
}

final _refProvider = Provider<Ref>((ref) => ref);
