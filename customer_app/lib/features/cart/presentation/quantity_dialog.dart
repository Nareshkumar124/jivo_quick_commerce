import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../../app/theme.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../../shared/formatting/formatters.dart';
import '../../../shared/widgets/product_image.dart';
import '../../catalog/domain/catalog_models.dart';
import 'cart_flow_theme.dart';

/// How the customer sets a quantity: ADD and the quantity box open it. A
/// bottom sheet (Home v3 look) with − / +, quick-pick chips and a digits-only
/// field, so bulk orders (e.g. 100 cartons of water) can be typed.
///
/// Prefilled with [initial] (default [current]; ADD passes the variant's
/// minimum). Allowed: 0 (removes the line) to [max] (the item's cap,
/// `orderable_quantity`), never 1 to [min] - 1. Anything else is refused
/// inline and nothing is sent. Returns the new quantity, or null when
/// cancelled or unchanged. The caller sends it in one request; the server
/// still checks it.
///
/// [variant] and [productName] are optional and only decorate the sheet
/// (photo, name, size, the server's price and price tiers); they never
/// change what is allowed or returned. No total is computed here.
Future<int?> showQuantityDialog(
  BuildContext context, {
  required int current,
  required int max,
  required int min,
  int? initial,
  CatalogVariant? variant,
  String? productName,
}) => showModalBottomSheet<int>(
  context: context,
  useRootNavigator: true,
  isScrollControlled: true,
  useSafeArea: true,
  showDragHandle: false,
  backgroundColor: Colors.transparent,
  builder: (context) => _QuantityDialog(
    current: current,
    initial: initial ?? current,
    max: max,
    min: min < 1 ? 1 : min,
    variant: variant,
    productName: productName,
  ),
);

/// Quick-pick values; each is enabled only when the rules allow it.
const _quickPicks = [1, 2, 5, 10, 20];

class _QuantityDialog extends StatefulWidget {
  const _QuantityDialog({
    required this.current,
    required this.initial,
    required this.max,
    required this.min,
    this.variant,
    this.productName,
  });

  final int current;
  final int initial;
  final int max;
  final int min;
  final CatalogVariant? variant;
  final String? productName;

  @override
  State<_QuantityDialog> createState() => _QuantityDialogState();
}

class _QuantityDialogState extends State<_QuantityDialog> {
  late final _field = TextEditingController(text: '${widget.initial}')
    ..selection = TextSelection(
      baseOffset: 0,
      extentOffset: '${widget.initial}'.length,
    );
  String? _error;

  @override
  void dispose() {
    _field.dispose();
    super.dispose();
  }

  int? get _typed => int.tryParse(_field.text);

  bool _allowed(int q) => q == 0 || (q >= widget.min && q <= widget.max);

  /// The inline reason [quantity] can't be sent, or null when it can.
  String? _problem(AppLocalizations l10n, int? quantity) {
    if (quantity == null) return l10n.typeQuantityEmpty;
    if (quantity > widget.max) {
      return widget.max <= 0 ? l10n.outOfStock : l10n.maxQtyReached(widget.max);
    }
    if (quantity > 0 && quantity < widget.min) {
      return l10n.minQtyPerOrder(widget.min);
    }
    return null;
  }

  void _submit() {
    final quantity = int.tryParse(_field.text);
    final problem = _problem(AppLocalizations.of(context), quantity);
    if (problem != null) {
      setState(() => _error = problem);
      return;
    }
    Navigator.of(context).pop(quantity == widget.current ? null : quantity);
  }

  /// Puts [q] in the field (− / + / chips); Update still validates it.
  void _set(int q) {
    final text = '$q';
    setState(() {
      _error = null;
      _field.value = TextEditingValue(
        text: text,
        selection: TextSelection.collapsed(offset: text.length),
      );
    });
  }

  /// One step down; between 1 and min - 1 jumps to 0 (remove).
  int? get _minusTarget {
    final q = _typed ?? 0;
    if (q <= 0) return null;
    final next = q - 1;
    if (next > widget.max) return widget.max;
    return next > 0 && next < widget.min ? 0 : next;
  }

  /// One step up; below the minimum jumps to it; never above the cap.
  int? get _plusTarget {
    final q = _typed ?? 0;
    var next = q + 1;
    if (next < widget.min) next = widget.min;
    return next > widget.max ? null : next;
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final cc = context.customerColors;
    final bottomInset = MediaQuery.viewInsetsOf(context).bottom;
    return Theme(
      data: cartFlowTheme(Theme.of(context)),
      child: Padding(
        padding: EdgeInsets.only(bottom: bottomInset),
        child: Material(
          key: const Key('qty-dialog'),
          color: cc.cardSurface,
          shape: const RoundedRectangleBorder(
            borderRadius: BorderRadius.vertical(top: Radius.circular(28)),
          ),
          clipBehavior: Clip.antiAlias,
          child: SafeArea(
            top: false,
            child: SingleChildScrollView(
              padding: const EdgeInsets.fromLTRB(20, 10, 20, 20),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Center(
                    child: Container(
                      width: 40,
                      height: 4,
                      decoration: BoxDecoration(
                        color: cc.hairline,
                        borderRadius: BorderRadius.circular(2),
                      ),
                    ),
                  ),
                  const SizedBox(height: 6),
                  _titleRow(l10n, cc),
                  if (widget.variant != null) ...[
                    const SizedBox(height: 8),
                    _productHeader(l10n, cc, widget.variant!),
                  ],
                  const SizedBox(height: 20),
                  _stepperRow(l10n, cc),
                  const SizedBox(height: 16),
                  _chips(cc),
                  const SizedBox(height: 14),
                  _messages(l10n, cc),
                  const SizedBox(height: 18),
                  FilledButton(
                    key: const Key('qty-update'),
                    onPressed: _submit,
                    style: FilledButton.styleFrom(
                      minimumSize: const Size.fromHeight(52),
                    ),
                    child: Text(l10n.typeQuantityUpdate),
                  ),
                  if (widget.current > 0) ...[
                    const SizedBox(height: 6),
                    TextButton.icon(
                      key: const Key('qty-remove'),
                      onPressed: () => Navigator.of(context).pop(0),
                      style: TextButton.styleFrom(
                        foregroundColor: Theme.of(context).colorScheme.error,
                        minimumSize: const Size.fromHeight(48),
                      ),
                      icon: const Icon(Icons.delete_outline_rounded),
                      label: Text(l10n.removeAction),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _titleRow(AppLocalizations l10n, CustomerColors cc) => Row(
    children: [
      Expanded(
        child: Text(
          l10n.typeQuantityTitle,
          style: TextStyle(
            fontFamily: customerFontFamily,
            color: cc.ink,
            fontSize: 20,
            fontWeight: FontWeight.w800,
          ),
        ),
      ),
      IconButton(
        key: const Key('qty-cancel'),
        tooltip: l10n.cancel,
        onPressed: () => Navigator.of(context).pop(),
        style: IconButton.styleFrom(
          backgroundColor: cc.pageBackground,
          minimumSize: const Size(48, 48),
        ),
        icon: Icon(Icons.close_rounded, color: cc.ink),
      ),
    ],
  );

  Widget _productHeader(
    AppLocalizations l10n,
    CustomerColors cc,
    CatalogVariant v,
  ) {
    final name = widget.productName;
    return Container(
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(
        color: cc.pageBackground,
        borderRadius: BorderRadius.circular(CustomerShape.buttonRadius + 4),
      ),
      child: Row(
        children: [
          Container(
            width: 60,
            height: 60,
            padding: const EdgeInsets.all(6),
            decoration: BoxDecoration(
              color: cc.mintTint,
              borderRadius: BorderRadius.circular(CustomerShape.buttonRadius),
            ),
            child: ProductImage(url: v.imageUrl, onWell: true),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                if (name != null)
                  Text(
                    name,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      fontFamily: customerFontFamily,
                      color: cc.ink,
                      fontSize: 15,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                Text(
                  v.name,
                  style: TextStyle(
                    fontFamily: customerFontFamily,
                    color: cc.inkSecondary,
                    fontSize: 13,
                  ),
                ),
                const SizedBox(height: 2),
                Text.rich(
                  TextSpan(
                    children: [
                      TextSpan(
                        text: displayRupees(v.sellingPrice),
                        style: TextStyle(
                          color: cc.brandGreen,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                      TextSpan(
                        text: ' ${l10n.perCarton}',
                        style: TextStyle(color: cc.inkMuted),
                      ),
                    ],
                  ),
                  style: const TextStyle(
                    fontFamily: customerFontFamily,
                    fontSize: 14,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _roundButton({
    required Key key,
    required IconData icon,
    required String label,
    required int? target,
    required CustomerColors cc,
  }) {
    final enabled = target != null;
    return Semantics(
      button: true,
      label: label,
      excludeSemantics: true,
      child: IconButton(
        key: key,
        onPressed: enabled ? () => _set(target) : null,
        style: IconButton.styleFrom(
          backgroundColor: cc.mintTint,
          foregroundColor: cc.deepGreen,
          disabledBackgroundColor: cc.pageBackground,
          disabledForegroundColor: cc.inkMuted.withValues(alpha: 0.5),
          minimumSize: const Size(56, 56),
          shape: const CircleBorder(),
        ),
        icon: Icon(icon, size: 28),
      ),
    );
  }

  Widget _stepperRow(AppLocalizations l10n, CustomerColors cc) {
    final who = widget.productName ?? l10n.typeQuantityField;
    final border = OutlineInputBorder(
      borderRadius: BorderRadius.circular(CustomerShape.buttonRadius + 4),
      borderSide: BorderSide(color: cc.hairline),
    );
    return Row(
      children: [
        _roundButton(
          key: const Key('qty-minus'),
          icon: Icons.remove_rounded,
          label: l10n.decreaseQuantitySemantics(who),
          target: _minusTarget,
          cc: cc,
        ),
        const SizedBox(width: 12),
        Expanded(
          child: TextField(
            key: const Key('qty-field'),
            controller: _field,
            autofocus: true,
            keyboardType: TextInputType.number,
            textInputAction: TextInputAction.done,
            textAlign: TextAlign.center,
            // Whole numbers only: no sign, decimal point or spaces.
            inputFormatters: [
              FilteringTextInputFormatter.digitsOnly,
              LengthLimitingTextInputFormatter(5),
            ],
            style: TextStyle(
              fontFamily: customerFontFamily,
              color: cc.ink,
              fontSize: 32,
              fontWeight: FontWeight.w800,
            ),
            decoration: InputDecoration(
              semanticCounterText: '',
              hintText: l10n.typeQuantityField,
              hintStyle: TextStyle(
                fontSize: 16,
                color: cc.inkMuted,
                fontWeight: FontWeight.w500,
              ),
              filled: true,
              fillColor: cc.pageBackground,
              contentPadding: const EdgeInsets.symmetric(
                horizontal: 8,
                vertical: 10,
              ),
              border: border,
              enabledBorder: border,
              focusedBorder: border.copyWith(
                borderSide: BorderSide(color: cc.brandGreen, width: 2),
              ),
            ),
            onChanged: (_) => setState(() => _error = null),
            onSubmitted: (_) => _submit(),
          ),
        ),
        const SizedBox(width: 12),
        _roundButton(
          key: const Key('qty-plus'),
          icon: Icons.add_rounded,
          label: l10n.increaseQuantitySemantics(who),
          target: _plusTarget,
          cc: cc,
        ),
      ],
    );
  }

  Widget _chips(CustomerColors cc) {
    final values = {..._quickPicks, if (widget.min > 1) widget.min}.toList()
      ..sort();
    final typed = _typed;
    return Wrap(
      alignment: WrapAlignment.center,
      spacing: 8,
      runSpacing: 8,
      children: [
        for (final v in values)
          _Chip(
            key: Key('qty-chip-$v'),
            value: v,
            selected: typed == v,
            onTap: v > 0 && _allowed(v) ? () => _set(v) : null,
            cc: cc,
          ),
      ],
    );
  }

  /// The error when there is one; otherwise the rules as live hints.
  Widget _messages(AppLocalizations l10n, CustomerColors cc) {
    final error = _error;
    if (error != null) {
      return Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
        decoration: BoxDecoration(
          color: Theme.of(context).colorScheme.errorContainer,
          borderRadius: BorderRadius.circular(CustomerShape.buttonRadius),
        ),
        child: Row(
          children: [
            Icon(
              Icons.error_outline_rounded,
              size: 20,
              color: Theme.of(context).colorScheme.onErrorContainer,
            ),
            const SizedBox(width: 8),
            Expanded(
              child: Text(
                error,
                style: TextStyle(
                  fontFamily: customerFontFamily,
                  fontSize: 13,
                  fontWeight: FontWeight.w600,
                  color: Theme.of(context).colorScheme.onErrorContainer,
                ),
              ),
            ),
          ],
        ),
      );
    }
    final v = widget.variant;
    final hints = <String>[
      if (widget.min > 1) l10n.minQtyPerOrder(widget.min),
      if (widget.max > 0) l10n.maxQtyReached(widget.max),
      if (v?.unitsLeft != null) l10n.onlyLeft(v!.unitsLeft!),
      l10n.typeQuantityHint,
    ];
    final tiers = v?.priceTiers ?? const <PriceTier>[];
    final hintStyle = TextStyle(
      fontFamily: customerFontFamily,
      fontSize: 13,
      color: cc.inkSecondary,
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        for (final h in hints)
          Padding(
            padding: const EdgeInsets.only(bottom: 4),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Padding(
                  padding: const EdgeInsets.only(top: 2),
                  child: Icon(
                    Icons.info_outline_rounded,
                    size: 16,
                    color: cc.inkMuted,
                  ),
                ),
                const SizedBox(width: 6),
                Expanded(child: Text(h, style: hintStyle)),
              ],
            ),
          ),
        if (tiers.isNotEmpty) ...[
          const SizedBox(height: 6),
          Wrap(
            spacing: 6,
            runSpacing: 6,
            children: [
              for (final t in tiers)
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 10,
                    vertical: 6,
                  ),
                  decoration: BoxDecoration(
                    color: cc.yellow.withValues(alpha: 0.35),
                    borderRadius: BorderRadius.circular(999),
                  ),
                  child: Text(
                    l10n.priceTierChip(
                      l10n.priceTierFromShort(t.minOrderUnits),
                      displayRupees(t.price),
                    ),
                    style: TextStyle(
                      fontFamily: customerFontFamily,
                      fontSize: 12,
                      fontWeight: FontWeight.w700,
                      color: cc.onYellow,
                    ),
                  ),
                ),
            ],
          ),
        ],
      ],
    );
  }
}

class _Chip extends StatelessWidget {
  const _Chip({
    required this.value,
    required this.selected,
    required this.onTap,
    required this.cc,
    super.key,
  });

  final int value;
  final bool selected;
  final VoidCallback? onTap;
  final CustomerColors cc;

  @override
  Widget build(BuildContext context) {
    final enabled = onTap != null;
    final bg = selected
        ? cc.brandGreen
        : enabled
        ? cc.cardSurface
        : cc.pageBackground;
    final fg = selected
        ? Colors.white
        : enabled
        ? cc.deepGreen
        : cc.inkMuted.withValues(alpha: 0.5);
    return Semantics(
      button: true,
      selected: selected,
      enabled: enabled,
      child: Material(
        color: bg,
        shape: StadiumBorder(
          side: BorderSide(
            color: selected
                ? cc.brandGreen
                : enabled
                ? cc.hairline
                : Colors.transparent,
          ),
        ),
        child: InkWell(
          customBorder: const StadiumBorder(),
          onTap: onTap,
          child: ConstrainedBox(
            constraints: const BoxConstraints(minWidth: 56, minHeight: 48),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 14),
              child: Center(
                widthFactor: 1,
                child: Text(
                  '$value',
                  style: TextStyle(
                    fontFamily: customerFontFamily,
                    fontSize: 16,
                    fontWeight: FontWeight.w800,
                    color: fg,
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
