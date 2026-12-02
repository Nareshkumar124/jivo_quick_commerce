import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';
import 'package:google_maps_flutter/google_maps_flutter.dart';

import '../../../app/redirect.dart';
import '../../../app/repositories.dart';
import '../../../app/theme.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../../shared/widgets/state_views.dart';
import '../../addresses/data/device_location.dart';
import '../../launch/presentation/entry_style.dart';
import 'delivery_controller.dart';
import 'location_flow.dart';

/// Where the map opens without a better point: central New Delhi.
const kDefaultMapCenter = (lat: 28.613939, lng: 77.209023);

/// What the picker returns: the pin and, when reverse geocoding found one,
/// its address.
typedef PickedLocation = ({GeoPoint point, String? address});

/// The picker's route `extra` when it is opened from the address form
/// (CA-07): there, "Enter address manually" just goes back to the form.
class MapPickerArgs {
  const MapPickerArgs({this.initial, this.fromAddressForm = false});

  final GeoPoint? initial;
  final bool fromAddressForm;
}

/// Builds the map under the pin. A provider, so widget tests can swap the
/// Google Maps platform view for a plain widget.
typedef PinMapBuilder = Widget Function({
  required GeoPoint initial,
  required void Function(GoogleMapController controller) onCreated,
  required void Function(GeoPoint target) onCameraMove,
  required VoidCallback onCameraIdle,
});

final pinMapBuilderProvider = Provider<PinMapBuilder>((ref) => _googleMap);

Widget _googleMap({
  required GeoPoint initial,
  required void Function(GoogleMapController controller) onCreated,
  required void Function(GeoPoint target) onCameraMove,
  required VoidCallback onCameraIdle,
}) => GoogleMap(
  initialCameraPosition: CameraPosition(
    target: LatLng(initial.lat, initial.lng),
    zoom: 16,
  ),
  compassEnabled: false,
  myLocationButtonEnabled: false,
  mapToolbarEnabled: false,
  zoomControlsEnabled: false,
  onMapCreated: onCreated,
  onCameraMove: (position) => onCameraMove((
    lat: position.target.latitude,
    lng: position.target.longitude,
  )),
  onCameraIdle: onCameraIdle,
);

/// Map pin picker (`03 §3` #12, DL-80 Google Maps): the pin stays in the centre
/// while the map moves under it; the address under the pin is previewed;
/// "Confirm location" pops a [PickedLocation].
///
/// The map is only created when the build has a Maps API key (see README
/// "Google Maps key"). Without it, a fallback offers the current location
/// or manual entry.
class MapPickerScreen extends ConsumerStatefulWidget {
  const MapPickerScreen({
    this.initial,
    this.fromAddressForm = false,
    super.key,
  });

  final GeoPoint? initial;

  /// Opened from the address form: manual entry returns to it.
  final bool fromAddressForm;

  @override
  ConsumerState<MapPickerScreen> createState() => _MapPickerScreenState();
}

class _MapPickerScreenState extends ConsumerState<MapPickerScreen> {
  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final available = ref.watch(mapsAvailableProvider);
    return EntryTheme(
      child: Scaffold(
        appBar: AppBar(title: Text(l10n.mapPickerTitle)),
        body: switch (available) {
          AsyncData(value: true) => _PinMap(
            initial: widget.initial ?? kDefaultMapCenter,
          ),
          AsyncData() || AsyncError() => _MapUnavailable(
            fromAddressForm: widget.fromAddressForm,
          ),
          _ => const Center(child: CircularProgressIndicator()),
        },
      ),
    );
  }
}

class _PinMap extends ConsumerStatefulWidget {
  const _PinMap({required this.initial});

  final GeoPoint initial;

  @override
  ConsumerState<_PinMap> createState() => _PinMapState();
}

class _PinMapState extends ConsumerState<_PinMap> {
  GoogleMapController? _controller;
  late GeoPoint _center = widget.initial;
  late GeoPoint _target = widget.initial;

  /// The camera is moving: [_center] is stale until it settles, so Confirm
  /// is disabled.
  bool _moving = false;
  String? _address;
  bool _resolving = false;
  int _lookup = 0;
  bool _locating = false;

  @override
  void initState() {
    super.initState();
    _resolve(_center);
  }

  void _onCameraMove(GeoPoint target) {
    _target = target;
    if (!_moving) setState(() => _moving = true);
  }

  void _onCameraIdle() {
    final center = _target;
    if (_moving) setState(() => _moving = false);
    if (center == _center && _address != null) return;
    setState(() => _center = center);
    _resolve(center);
  }

  /// Looks up the address under the pin; only the latest lookup counts.
  Future<void> _resolve(GeoPoint point) async {
    final lookup = ++_lookup;
    setState(() {
      _resolving = true;
      _address = null;
    });
    final address = await ref.read(reverseGeocoderProvider).addressAt(point);
    if (!mounted || lookup != _lookup) return;
    setState(() {
      _resolving = false;
      _address = address;
    });
  }

  Future<void> _locateMe() async {
    setState(() => _locating = true);
    try {
      final point = await ref.read(deviceLocationProvider).current();
      await _controller?.animateCamera(
        CameraUpdate.newLatLngZoom(LatLng(point.lat, point.lng), 17),
      );
    } on LocationException catch (e) {
      if (mounted) {
        showMessage(
          context,
          locationFailureText(AppLocalizations.of(context), e.reason),
        );
      }
    } finally {
      if (mounted) setState(() => _locating = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final address = _address;
    return Column(
      children: [
        Expanded(
          child: Stack(
            alignment: Alignment.center,
            children: [
              ref.watch(pinMapBuilderProvider)(
                initial: widget.initial,
                onCreated: (controller) => _controller = controller,
                onCameraMove: _onCameraMove,
                onCameraIdle: _onCameraIdle,
              ),
              // The pin's tip marks the centre.
              IgnorePointer(
                child: Padding(
                  padding: const EdgeInsets.only(bottom: 48),
                  child: Icon(
                    Icons.location_pin,
                    size: 48,
                    color: context.customerColors.deepGreen,
                  ),
                ),
              ),
              Positioned(
                right: JivoSpacing.gutter,
                bottom: JivoSpacing.gutter,
                child: FloatingActionButton.small(
                  heroTag: null,
                  backgroundColor: context.customerColors.cardSurface,
                  foregroundColor: context.customerColors.brandGreen,
                  shape: const CircleBorder(),
                  tooltip: l10n.locateMe,
                  onPressed: _locating ? null : _locateMe,
                  child: _locating
                      ? const SizedBox.square(
                          dimension: 18,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Icon(Icons.my_location),
                ),
              ),
            ],
          ),
        ),
        DecoratedBox(
          decoration: BoxDecoration(
            color: context.customerColors.cardSurface,
            borderRadius: const BorderRadius.vertical(
              top: Radius.circular(CustomerShape.cardRadius),
            ),
            boxShadow: [
              BoxShadow(
                color: context.customerColors.greenShadow,
                blurRadius: 18,
                offset: const Offset(0, -6),
              ),
            ],
          ),
          child: SafeArea(
            top: false,
            child: Padding(
              padding: const EdgeInsets.all(CustomerShape.screenPadding),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    l10n.mapPickerHint,
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: context.customerColors.inkSecondary,
                    ),
                  ),
                  const SizedBox(height: JivoSpacing.xs),
                  Semantics(
                    liveRegion: true,
                    child: Text(
                      address ??
                          (_resolving
                              ? l10n.findingAddress
                              : l10n.pinCoordinates(
                                  formatCoordinate(_center.lat),
                                  formatCoordinate(_center.lng),
                                )),
                      key: const Key('pin-address'),
                      maxLines: 3,
                      overflow: TextOverflow.ellipsis,
                      style: theme.textTheme.titleSmall?.copyWith(
                        color: context.customerColors.ink,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                  ),
                  const SizedBox(height: JivoSpacing.lg),
                  BusyButton(
                    label: l10n.confirmLocation,
                    onPressed: _moving
                        ? null
                        : () => context.pop<PickedLocation>((
                            point: _center,
                            address: address,
                          )),
                  ),
                ],
              ),
            ),
          ),
        ),
      ],
    );
  }
}

/// No map in this build (no Maps API key): current location or manual
/// address entry. A key that is present but invalid or wrongly restricted
/// shows a grey map instead, since the Maps SDK doesn't report it to Dart.
class _MapUnavailable extends ConsumerStatefulWidget {
  const _MapUnavailable({required this.fromAddressForm});

  final bool fromAddressForm;

  @override
  ConsumerState<_MapUnavailable> createState() => _MapUnavailableState();
}

class _MapUnavailableState extends ConsumerState<_MapUnavailable> {
  bool _locating = false;
  LocationFailure? _failure;

  Future<void> _useCurrent() async {
    setState(() {
      _locating = true;
      _failure = null;
    });
    try {
      final point = await ref.read(deviceLocationProvider).current();
      if (mounted) {
        context.pop<PickedLocation>((point: point, address: null));
      }
    } on LocationException catch (e) {
      if (mounted) setState(() => _failure = e.reason);
    } finally {
      if (mounted) setState(() => _locating = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final failure = _failure;
    return Center(
      child: SingleChildScrollView(
        key: const Key('map-unavailable'),
        padding: const EdgeInsets.all(CustomerShape.screenPadding),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            IconWell(
              icon: Icons.map_outlined,
              tint: context.customerColors.aquaTint,
              iconColor: context.customerColors.tealButton,
              size: 80,
            ),
            const SizedBox(height: JivoSpacing.lg),
            Semantics(
              header: true,
              child: Text(
                l10n.mapUnavailableTitle,
                style: theme.textTheme.titleMedium?.copyWith(
                  color: context.customerColors.ink,
                  fontWeight: FontWeight.w800,
                ),
                textAlign: TextAlign.center,
              ),
            ),
            const SizedBox(height: JivoSpacing.sm),
            Text(
              l10n.mapUnavailableBody,
              textAlign: TextAlign.center,
              style: entryBodyStyle(context),
            ),
            if (failure != null) ...[
              const SizedBox(height: JivoSpacing.lg),
              Semantics(
                liveRegion: true,
                child: Text(
                  locationFailureText(l10n, failure),
                  textAlign: TextAlign.center,
                  style: TextStyle(color: theme.colorScheme.error),
                ),
              ),
              if (failure != LocationFailure.unavailable)
                TextButton(
                  onPressed: () =>
                      ref.read(deviceLocationProvider).openSettings(failure),
                  child: Text(l10n.openSettings),
                ),
            ],
            const SizedBox(height: JivoSpacing.xl),
            BusyButton(
              label: l10n.detectLocation,
              busy: _locating,
              onPressed: _useCurrent,
            ),
            const SizedBox(height: JivoSpacing.md),
            SizedBox(
              width: double.infinity,
              child: OutlinedButton(
                onPressed: () => widget.fromAddressForm
                    ? context.pop()
                    : context.pushReplacement(Routes.newAddress),
                child: Text(
                  widget.fromAddressForm
                      ? l10n.mapBackToForm
                      : l10n.enterAddressManually,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
