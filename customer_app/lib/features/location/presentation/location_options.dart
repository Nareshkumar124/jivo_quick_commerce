import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/redirect.dart';
import '../../../app/repositories.dart';
import '../../../app/theme.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../../shared/widgets/skeletons.dart';
import '../../addresses/data/device_location.dart';
import '../../addresses/presentation/address_controllers.dart';
import '../../addresses/presentation/address_screens.dart' show labelText;
import '../../launch/presentation/entry_style.dart';
import '../domain/delivery_location.dart';
import 'delivery_controller.dart';
import 'location_flow.dart';
import 'map_picker_screen.dart';

/// The ways to pick a delivery location: detect, map, saved addresses, add
/// one. Used by the location screen and the home address switcher.
/// [onChosen] runs after a location was selected.
class LocationOptions extends ConsumerStatefulWidget {
  const LocationOptions({required this.onChosen, super.key});

  final VoidCallback onChosen;

  @override
  ConsumerState<LocationOptions> createState() => _LocationOptionsState();
}

class _LocationOptionsState extends ConsumerState<LocationOptions> {
  bool _busy = false;
  LocationFailure? _failure;

  Future<void> _choose(DeliveryLocation location) async {
    setState(() => _busy = true);
    final chosen = await chooseDeliveryLocation(
      context,
      ref,
      location,
      onChecked: () {
        if (mounted) setState(() => _busy = false);
      },
    );
    if (mounted && chosen) widget.onChosen();
  }

  Future<void> _detect() async {
    final l10n = AppLocalizations.of(context);
    setState(() {
      _busy = true;
      _failure = null;
    });
    final GeoPoint point;
    try {
      point = await ref.read(deviceLocationProvider).current();
    } on LocationException catch (e) {
      if (mounted) {
        setState(() {
          _busy = false;
          _failure = e.reason;
        });
      }
      return;
    }
    if (!mounted) return;
    setState(() => _busy = false);
    // With a map, let the customer fine-tune the pin; without, use the fix.
    final hasMap = await ref.read(mapsAvailableProvider.future);
    if (!mounted) return;
    if (hasMap) {
      await _pickOnMap(initial: point);
    } else {
      await _choose(
        DeliveryLocation(point: point, title: l10n.currentLocationTitle),
      );
    }
  }

  Future<void> _pickOnMap({GeoPoint? initial}) async {
    final l10n = AppLocalizations.of(context);
    final picked = await context.push<PickedLocation>(
      Routes.mapPicker,
      extra: initial,
    );
    if (picked == null || !mounted) return;
    await _choose(
      DeliveryLocation(
        point: picked.point,
        title: l10n.pinnedLocationTitle,
        subtitle: picked.address,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final addresses = ref.watch(addressListProvider);
    final current = ref.watch(deliveryProvider.select((s) => s.location));
    final failure = _failure;
    final cc = context.customerColors;

    return Padding(
      padding: const EdgeInsets.symmetric(
        horizontal: CustomerShape.screenPadding,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          EntryCard(
            padding: const EdgeInsets.symmetric(vertical: JivoSpacing.sm),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (_busy) const LinearProgressIndicator(),
                ListTile(
                  key: const Key('detect-location'),
                  enabled: !_busy,
                  leading: IconWell(
                    icon: Icons.my_location,
                    tint: cc.mintTint,
                    iconColor: cc.brandGreen,
                  ),
                  title: Text(
                    l10n.detectLocation,
                    style: TextStyle(
                      color: cc.brandGreen,
                      fontWeight: FontWeight.w800,
                    ),
                  ),
                  onTap: _detect,
                ),
                // GPS indoors can take the full 15 s: say so (CA-09).
                if (_busy)
                  Padding(
                    padding: const EdgeInsets.fromLTRB(
                      JivoSpacing.gutter,
                      0,
                      JivoSpacing.gutter,
                      JivoSpacing.sm,
                    ),
                    child: Semantics(
                      liveRegion: true,
                      child: Text(
                        l10n.detectingLocation,
                        key: const Key('detecting-location'),
                        style: theme.textTheme.bodyMedium,
                      ),
                    ),
                  ),
                if (failure != null)
                  Padding(
                    padding: const EdgeInsets.symmetric(
                      horizontal: JivoSpacing.sm,
                    ),
                    child: Card(
                      color: theme.colorScheme.errorContainer,
                      elevation: 0,
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(
                          CustomerShape.buttonRadius,
                        ),
                      ),
                      child: Padding(
                        padding: const EdgeInsets.all(JivoSpacing.md),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Semantics(
                              liveRegion: true,
                              child: Text(
                                locationFailureText(l10n, failure),
                                style: TextStyle(
                                  color: theme.colorScheme.onErrorContainer,
                                ),
                              ),
                            ),
                            Wrap(
                              children: [
                                if (failure != LocationFailure.unavailable)
                                  TextButton(
                                    onPressed: () => ref
                                        .read(deviceLocationProvider)
                                        .openSettings(failure),
                                    child: Text(l10n.openSettings),
                                  ),
                                TextButton(
                                  onPressed: _detect,
                                  child: Text(l10n.retry),
                                ),
                              ],
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ListTile(
                  key: const Key('pick-on-map'),
                  enabled: !_busy,
                  leading: IconWell(
                    icon: Icons.map_outlined,
                    tint: cc.aquaTint,
                    iconColor: cc.tealButton,
                  ),
                  title: Text(
                    l10n.pickOnMap,
                    style: const TextStyle(fontWeight: FontWeight.w700),
                  ),
                  onTap: () => _pickOnMap(initial: current?.point),
                ),
                // A pin or detected location without a saved address: save it as
                // one, keeping the pin the customer chose (CA-07).
                if (current != null && current.addressId == null)
                  ListTile(
                    key: const Key('save-this-location'),
                    enabled: !_busy,
                    leading: IconWell(
                      icon: Icons.bookmark_add_outlined,
                      tint: cc.blueTint,
                      iconColor: cc.blueInk,
                    ),
                    title: Text(l10n.saveThisLocation),
                    subtitle: current.subtitle == null
                        ? null
                        : Text(
                            current.subtitle!,
                            maxLines: 2,
                            overflow: TextOverflow.ellipsis,
                          ),
                    onTap: () =>
                        context.push(Routes.newAddress, extra: current),
                  ),
                ListTile(
                  enabled: !_busy,
                  leading: IconWell(
                    icon: Icons.add,
                    tint: cc.creamTint,
                    iconColor: cc.amberInk,
                  ),
                  title: Text(
                    l10n.addAddress,
                    style: const TextStyle(fontWeight: FontWeight.w700),
                  ),
                  onTap: () => context.push(Routes.newAddress),
                ),
              ],
            ),
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(
              JivoSpacing.xs,
              CustomerShape.sectionGap,
              JivoSpacing.xs,
              JivoSpacing.md,
            ),
            child: Semantics(
              header: true,
              child: Text(
                l10n.addresses,
                style: theme.textTheme.titleMedium?.copyWith(
                  color: cc.ink,
                  fontWeight: FontWeight.w800,
                ),
              ),
            ),
          ),
          EntryCard(
            padding: const EdgeInsets.symmetric(vertical: JivoSpacing.sm),
            child: switch (addresses) {
              AsyncData(:final value) when value.isEmpty => Padding(
                padding: const EdgeInsets.all(JivoSpacing.gutter),
                child: Text(l10n.addressesEmpty),
              ),
              AsyncData(:final value) => Column(
                children: [
                  for (final address in value)
                    ListTile(
                      key: ValueKey('choose-address-${address.id}'),
                      enabled: !_busy,
                      leading: IconWell(
                        icon: Icons.location_on_outlined,
                        tint: cc.mintTint,
                        iconColor: cc.brandGreen,
                      ),
                      title: Text(
                        labelText(l10n, address),
                        style: const TextStyle(fontWeight: FontWeight.w700),
                      ),
                      subtitle: Text(
                        address.summary,
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                      ),
                      trailing: current?.addressId == address.id
                          ? Icon(Icons.check, color: cc.brandGreen)
                          : null,
                      onTap: () => _choose(
                        DeliveryLocation(
                          point: (
                            lat: address.input.lat,
                            lng: address.input.lng,
                          ),
                          title: labelText(l10n, address),
                          subtitle: address.summary,
                          addressId: address.id,
                        ),
                      ),
                    ),
                ],
              ),
              AsyncError(:final error) => ListTile(
                title: Text(describeError(context, error)),
                trailing: TextButton(
                  onPressed: () => ref.invalidate(addressListProvider),
                  child: Text(l10n.retry),
                ),
              ),
              _ => const Padding(
                padding: EdgeInsets.all(JivoSpacing.gutter),
                child: SkeletonSemantics(
                  child: Column(
                    children: [
                      SkeletonBox(height: 48, width: double.infinity),
                      SizedBox(height: JivoSpacing.sm),
                      SkeletonBox(height: 48, width: double.infinity),
                    ],
                  ),
                ),
              ),
            },
          ),
        ],
      ),
    );
  }
}

/// The address switcher, opened from the home header (`03 §2.3`).
Future<void> showAddressSwitcher(BuildContext context) =>
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      useSafeArea: true,
      backgroundColor: const CustomerColors().pageBackground,
      builder: (sheetContext) => DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.6,
        maxChildSize: 0.95,
        builder: (context, scroll) => ListView(
          controller: scroll,
          padding: const EdgeInsets.only(bottom: CustomerShape.sectionGap),
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(
                CustomerShape.screenPadding,
                0,
                CustomerShape.screenPadding,
                JivoSpacing.lg,
              ),
              child: Semantics(
                header: true,
                child: Text(
                  AppLocalizations.of(context).selectLocation,
                  style: Theme.of(context).textTheme.titleLarge?.copyWith(
                    color: context.customerColors.ink,
                    fontWeight: FontWeight.w800,
                  ),
                ),
              ),
            ),
            LocationOptions(onChosen: () => Navigator.pop(sheetContext)),
          ],
        ),
      ),
    );
