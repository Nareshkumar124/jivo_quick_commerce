import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/env.dart';
import '../../../app/providers.dart';
import '../../../app/routes.dart';
import '../../../app/theme.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/errors/rider_error_codes.dart';
import '../../../shared/widgets/offline_banner.dart';
import '../../../shared/widgets/primary_action_bar.dart';
import '../../../shared/widgets/sensitive_number_field.dart';
import '../../launch/presentation/launch_controller.dart';
import '../data/fake_task_backend.dart';
import '../domain/rider_task.dart';
import '../domain/task_rules.dart';
import '../domain/task_status.dart';
import 'at_customer_step.dart';
import 'cod_amount_changed_notice.dart';
import 'collection_notice.dart';
import 'navigation_panel.dart';
import 'task_flow_controller.dart';
import 'task_map_section.dart';
import 'task_providers.dart';
import 'task_style.dart';
import 'task_text.dart';

/// The current task, one step per screen (04 §2.5–§2.6, screens 10–14). The
/// step always follows the task state the server reported last.
class TaskScreen extends ConsumerWidget {
  const TaskScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final state = ref.watch(taskFlowControllerProvider);
    final controller = ref.read(taskFlowControllerProvider.notifier);
    final task = state.task;

    if (state.notice == TaskNotice.unassigned) {
      return _EndScreen(
        icon: Icons.swap_horiz,
        tone: TaskEndTone.warning,
        title: l10n.taskUnassignedTitle,
        body: l10n.taskUnassignedBody,
        onDone: controller.finish,
      );
    }
    if (state.notice == TaskNotice.unconfirmed) {
      return const _UnconfirmedScreen();
    }
    if (task == null) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }
    return switch (task.status) {
      TaskStatus.assigned => _GoToStoreStep(task: task),
      TaskStatus.atStore => _PickupStep(task: task),
      TaskStatus.pickedUp => _GoToCustomerStep(task: task),
      TaskStatus.atCustomer => AtCustomerStep(
        key: ValueKey(task.id),
        task: task,
      ),
      TaskStatus.delivered => _EndScreen(
        icon: Icons.check_circle,
        tone: TaskEndTone.success,
        title: l10n.taskDeliveredTitle,
        // Earned (`earnings.total`) once DELIVERED; else the estimate.
        body: switch (task.earningsTotal ?? task.payout) {
          null => l10n.taskDeliveredBody,
          final amount => l10n.taskDeliveredEarned(formatRupees(amount)),
        },
        onDone: controller.finish,
      ),
      TaskStatus.failed || TaskStatus.returning => _ReturnStep(task: task),
      TaskStatus.returned => _EndScreen(
        icon: Icons.assignment_return,
        title: l10n.taskReturnedTitle,
        body: l10n.taskReturnedBody,
        onDone: controller.finish,
      ),
      TaskStatus.cancelled => _EndScreen(
        icon: Icons.cancel_outlined,
        tone: TaskEndTone.danger,
        title: l10n.taskCancelledTitle,
        body: l10n.taskCancelledBody,
        onDone: controller.finish,
      ),
      _ => _EndScreen(
        icon: Icons.help_outline,
        title: l10n.taskUnknownTitle,
        body: l10n.taskUnknownBody,
        onDone: controller.load,
        doneLabel: l10n.retry,
      ),
    };
  }
}

/// Scaffold shared by the steps (`design/screens/rider/task-step-shell.md`):
/// title and order number (18 sp / 700), the offline banner after a network
/// error, a refresh action, pull to refresh, and the actions pinned at the
/// bottom. After a network error the primary reads "Try again: {label}"
/// until the next success (shell §3).
class TaskStepScaffold extends ConsumerWidget {
  const TaskStepScaffold({
    required this.task,
    required this.title,
    required this.content,
    required this.actions,
    this.bottomInBody = false,
    super.key,
  });

  final RiderTask task;
  final String title;
  final List<Widget> content;
  final Widget actions;

  /// Keep the actions above the keyboard (steps with a text field).
  final bool bottomInBody;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final controller = ref.read(taskFlowControllerProvider.notifier);
    final offline = ref.watch(
      taskFlowControllerProvider.select((s) => isNetworkError(s.error)),
    );
    final list = RefreshIndicator(
      onRefresh: controller.load,
      child: ListView(
        key: const Key('task-list'),
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(
          TaskSpace.pad,
          16,
          TaskSpace.pad,
          TaskSpace.section,
        ),
        children: [
          Align(
            alignment: AlignmentDirectional.centerStart,
            child: TaskPill(
              background: TaskPalette.mint,
              foreground: TaskPalette.deep,
              child: Text(
                l10n.taskOrderNumber(task.orderNumber),
                key: const Key('task-order-number'),
                style: const TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.w800,
                ),
              ),
            ),
          ),
          const SizedBox(height: 12),
          ...content,
          const _DevTaskTools(),
        ],
      ),
    );
    final bar = TaskActionSheet(
      child: PrimaryActionRetry(retrying: offline, child: actions),
    );
    return PopScope(
      canPop: false,
      child: TaskThemed(
        child: Scaffold(
          appBar: AppBar(
            automaticallyImplyLeading: false,
            toolbarHeight: 64,
            title: Text(title, key: const Key('task-title')),
            actions: [
              IconButton(
                key: const Key('task-refresh'),
                tooltip: l10n.taskRefresh,
                onPressed: controller.load,
                icon: const Icon(Icons.refresh),
              ),
            ],
          ),
          body: Column(
            children: [
              if (offline)
                OfflineBanner(
                  key: const Key('task-offline-banner'),
                  message: l10n.taskOfflineBanner,
                ),
              Expanded(child: list),
              if (bottomInBody) bar,
            ],
          ),
          bottomNavigationBar: bottomInBody ? null : bar,
        ),
      ),
    );
  }
}

/// The last request failed for lack of network (shell §3).
bool isNetworkError(ApiError? error) =>
    error != null &&
    (error.code == ApiErrorCode.network || error.code == ApiErrorCode.timeout);

/// The last action error (server or local) for the bottom bar.
String? taskStepError(
  BuildContext context,
  TaskFlowState state, {
  TaskAction? action,
}) {
  final error = state.error;
  if (error != null) return taskErrorText(context, error, action: action);
  final local = state.localError;
  return local == null
      ? null
      : taskLocalErrorText(AppLocalizations.of(context), local);
}

Future<void> openNavigation(
  BuildContext context,
  WidgetRef ref,
  GeoPoint to,
  String label,
) async {
  final messenger = ScaffoldMessenger.of(context);
  final text = AppLocalizations.of(context).taskNoMapsApp;
  final opened = await ref
      .read(navigationLauncherProvider)
      .navigateTo(to, label: label);
  if (!opened) messenger.showSnackBar(SnackBar(content: Text(text)));
}

class _GoToStoreStep extends ConsumerWidget {
  const _GoToStoreStep({required this.task});

  final RiderTask task;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final state = ref.watch(taskFlowControllerProvider);
    final controller = ref.read(taskFlowControllerProvider.notifier);
    return TaskStepScaffold(
      task: task,
      title: l10n.taskGoToStoreTitle,
      content: [
        NavigationPanel(task: task),
        _PlaceCard(
          icon: Icons.store,
          title: task.store.name,
          lines: [task.store.address],
        ),
        StoreStatusBanner(progress: task.storeProgress),
      ],
      actions: PrimaryActionBar(
        // Navigate sits in the sticky quick row (pickup.md §1, RD-07).
        quickRow: [
          _NavigateButton(
            buttonKey: const Key('navigate-store'),
            onPressed: () => openNavigation(
              context,
              ref,
              task.store.location,
              task.store.name,
            ),
          ),
        ],
        buttonKey: const Key('task-arrived-store'),
        label: l10n.taskArrivedStore,
        busy: state.busy != null,
        onPressed: controller.arrivedAtStore,
        errorKey: const Key('task-error'),
        error: taskStepError(context, state, action: TaskAction.arrivedStore),
      ),
    );
  }
}

class _PickupStep extends ConsumerStatefulWidget {
  const _PickupStep({required this.task});

  final RiderTask task;

  @override
  ConsumerState<_PickupStep> createState() => _PickupStepState();
}

class _PickupStepState extends ConsumerState<_PickupStep> {
  final _code = TextEditingController();
  final _focus = FocusNode();

  @override
  void dispose() {
    _code.dispose();
    _focus.dispose();
    super.dispose();
  }

  Future<void> _scan() async {
    ref.read(taskFlowControllerProvider.notifier).clearError();
    final code = await context.push<String>(Routes.taskScan);
    if (code == null || !mounted) return;
    setState(() => _code.text = pickupCodeFromPayload(code) ?? '');
    await _confirm(code);
  }

  Future<void> _confirm(String code) async {
    final controller = ref.read(taskFlowControllerProvider.notifier);
    await controller.pickup(code);
    if (!mounted) return;
    final error = ref.read(taskFlowControllerProvider).error;
    if (error != null &&
        (error.riderCode == RiderErrorCode.pickupCodeInvalid ||
            error.code == ApiErrorCode.validationError)) {
      // Wrong code: clear it and focus the field for the next try, as the
      // delivery OTP does (device test 2026-11-17; pickup.md §2). The
      // message stays next to the field until the rider types.
      unawaited(HapticFeedback.mediumImpact());
      setState(_code.clear);
      _focus.requestFocus();
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final colors = RiderColors.of(context);
    final task = widget.task;
    final state = ref.watch(taskFlowControllerProvider);
    final controller = ref.read(taskFlowControllerProvider.notifier);
    final busy = state.busy != null;
    final length = _code.text.length;
    final complete = length == kPickupCodeLength;

    if (state.pickupLocked) return _PickupLocked(task: task);

    final scanButtonLabel = Text(l10n.pickupScan);
    const scanIcon = Icon(Icons.qr_code_scanner);

    // A wrong code is said once, next to the field (with the tries left),
    // not again in the action bar (device test 2026-11-17).
    final wrongCode = state.error?.riderCode == RiderErrorCode.pickupCodeInvalid
        ? taskErrorText(context, state.error!, action: TaskAction.pickup)
        : null;
    final left = state.pickupAttemptsRemaining;
    final fieldMessage =
        wrongCode ??
        (left != null && left < kMaxPickupAttempts
            ? l10n.pickupCodeWrongLeft(left)
            : null);
    final barError = wrongCode != null
        ? null
        : taskStepError(context, state, action: TaskAction.pickup);

    final PrimaryActionBar actions;
    if (complete) {
      actions = PrimaryActionBar(
        buttonKey: const Key('task-pickup'),
        label: l10n.taskPickup,
        busy: busy,
        onPressed: () => _confirm(_code.text),
        errorKey: const Key('task-error'),
        error: barError,
        secondary: [
          OutlinedButton.icon(
            key: const Key('pickup-scan'),
            onPressed: busy ? null : _scan,
            icon: scanIcon,
            label: scanButtonLabel,
          ),
        ],
      );
    } else {
      final error = barError;
      actions = PrimaryActionBar(
        buttonKey: const Key('pickup-scan'),
        label: l10n.pickupScan,
        busy: busy,
        onPressed: _scan,
        errorKey: const Key('task-error'),
        error: error,
        hint: length > 0
            ? l10n.pickupEnterAll
            : (task.storeProgress == StoreOrderProgress.packing
                  ? l10n.pickupNotPacked
                  : null),
        secondary: [
          if (length == 0)
            OutlinedButton(
              key: const Key('pickup-type'),
              onPressed: busy ? null : _focus.requestFocus,
              child: Text(l10n.pickupTypeCode),
            ),
        ],
      );
    }

    return TaskStepScaffold(
      task: task,
      title: l10n.taskPickupTitle,
      bottomInBody: true,
      content: [
        StoreStatusBanner(progress: task.storeProgress),
        const SizedBox(height: TaskSpace.section),
        Text(
          l10n.pickupCodeHelp,
          style: theme.textTheme.bodyLarge?.copyWith(
            color: TaskPalette.text,
            fontWeight: FontWeight.w600,
          ),
        ),
        const SizedBox(height: 12),
        if (fieldMessage != null)
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: Text(
              fieldMessage,
              key: const Key('pickup-attempts-left'),
              style: TextStyle(
                fontSize: 18,
                fontWeight: FontWeight.w700,
                color: theme.colorScheme.error,
              ),
            ),
          ),
        SizedBox(
          height: 64,
          child: TextField(
            key: const Key('pickup-code'),
            controller: _code,
            focusNode: _focus,
            textCapitalization: TextCapitalization.characters,
            autocorrect: false,
            enableSuggestions: false,
            textAlign: TextAlign.center,
            style: const TextStyle(
              fontSize: 32,
              fontWeight: FontWeight.w800,
              fontFamily: 'monospace',
              letterSpacing: 8,
              color: TaskPalette.text,
            ),
            inputFormatters: [
              const UpperCaseTextFormatter(),
              FilteringTextInputFormatter.allow(RegExp('[A-Za-z0-9]')),
              LengthLimitingTextInputFormatter(kPickupCodeLength),
            ],
            decoration: InputDecoration(labelText: l10n.pickupCodeLabel),
            onChanged: (_) {
              controller.clearError();
              setState(() {});
            },
            onSubmitted: (value) {
              if (value.length == kPickupCodeLength) _confirm(value);
            },
          ),
        ),
        // Below the code field, small and hideable, so typing the code
        // stays easy (user request 2026-11-23).
        TaskMapSection(
          task: task,
          target: TaskMapTarget.store,
          section: 'pickup',
        ),
        const SizedBox(height: 16),
        Container(
          padding: const EdgeInsets.fromLTRB(
            TaskSpace.pad,
            16,
            TaskSpace.pad,
            8,
          ),
          decoration: taskCardDecoration(),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  const TaskIconBadge(
                    icon: Icons.shopping_bag_outlined,
                    size: 40,
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Text(
                      l10n.pickupCheckBag(task.items.length),
                      style: theme.textTheme.titleMedium?.copyWith(
                        fontWeight: FontWeight.w800,
                        color: TaskPalette.text,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              for (final (index, item) in task.items.indexed) ...[
                if (index > 0)
                  const Divider(height: 1, color: Color(0xFFE3EAE4)),
                Padding(
                  padding: const EdgeInsets.symmetric(vertical: 10),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Container(
                        constraints: const BoxConstraints(minWidth: 56),
                        margin: const EdgeInsetsDirectional.only(end: 12),
                        padding: const EdgeInsets.symmetric(
                          horizontal: 10,
                          vertical: 4,
                        ),
                        decoration: BoxDecoration(
                          color: TaskPalette.mint,
                          borderRadius: BorderRadius.circular(
                            TaskRadius.button,
                          ),
                        ),
                        child: Text(
                          '${item.quantity} ×',
                          textAlign: TextAlign.center,
                          style: const TextStyle(
                            fontSize: 22,
                            fontWeight: FontWeight.w800,
                            color: TaskPalette.deep,
                          ),
                        ),
                      ),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              item.name,
                              style: const TextStyle(
                                fontSize: 18,
                                fontWeight: FontWeight.w600,
                                color: TaskPalette.text,
                              ),
                            ),
                            if (item.unit != null)
                              Text(
                                item.unit!,
                                style: TextStyle(
                                  fontSize: 16,
                                  color: colors.textSecondary,
                                ),
                              ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ],
          ),
        ),
      ],
      actions: actions,
    );
  }
}

/// `PICKUP_CODE_LOCKED`: 5 wrong codes. No more tries from the phone; the
/// store staff or ops hand the order over (the task then moves on by
/// polling). Call the store, or check again.
class _PickupLocked extends ConsumerWidget {
  const _PickupLocked({required this.task});

  final RiderTask task;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final state = ref.watch(taskFlowControllerProvider);
    final controller = ref.read(taskFlowControllerProvider.notifier);
    final phone = task.store.phone;
    return TaskStepScaffold(
      task: task,
      title: l10n.pickupLockedTitle,
      content: [
        Container(
          key: const Key('pickup-locked'),
          padding: const EdgeInsets.all(TaskSpace.pad),
          decoration: taskCardDecoration(
            color: TaskPalette.peach,
            shadow: false,
          ),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const TaskIconBadge(
                icon: Icons.lock_outline,
                size: 44,
                background: TaskPalette.card,
                foreground: TaskPalette.dangerText,
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Text(
                  l10n.pickupCodeLocked,
                  style: const TextStyle(
                    fontSize: 18,
                    fontWeight: FontWeight.w600,
                    color: TaskPalette.text,
                  ),
                ),
              ),
            ],
          ),
        ),
      ],
      actions: PrimaryActionBar(
        buttonKey: const Key('task-check'),
        label: l10n.taskCheckStatus,
        busy: state.refreshing,
        onPressed: controller.load,
        secondary: [
          if (phone != null && phone.trim().isNotEmpty)
            OutlinedButton.icon(
              key: const Key('pickup-call-store'),
              onPressed: () => ref
                  .read(urlOpenerProvider)
                  .open(Uri(scheme: 'tel', path: phone)),
              icon: const Icon(Icons.call),
              label: Text(l10n.pickupCallStore),
            ),
        ],
      ),
    );
  }
}

class _GoToCustomerStep extends ConsumerWidget {
  const _GoToCustomerStep({required this.task});

  final RiderTask task;

  Future<void> _override(BuildContext context, WidgetRef ref) async {
    final l10n = AppLocalizations.of(context);
    final reason = await showModalBottomSheet<String>(
      context: context,
      backgroundColor: TaskPalette.card,
      showDragHandle: true,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(
          top: Radius.circular(TaskRadius.card),
        ),
      ),
      builder: (sheet) => SafeArea(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            ListTile(
              title: Text(
                l10n.arrivedOverrideTitle,
                style: const TextStyle(
                  fontSize: 20,
                  fontWeight: FontWeight.w800,
                  color: TaskPalette.text,
                ),
              ),
            ),
            for (final (key, text) in [
              ('PIN_WRONG', l10n.arrivedOverridePinWrong),
              ('GATE_OR_LOBBY', l10n.arrivedOverrideGate),
            ])
              ListTile(
                key: Key('override-$key'),
                minTileHeight: 56,
                title: Text(text),
                onTap: () => Navigator.of(sheet).pop(key),
              ),
          ],
        ),
      ),
    );
    if (reason == null) return;
    await ref
        .read(taskFlowControllerProvider.notifier)
        .arrivedAtCustomer(overrideReason: reason);
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final state = ref.watch(taskFlowControllerProvider);
    final controller = ref.read(taskFlowControllerProvider.notifier);
    final customer = task.customer;
    final outside = state.error?.code == ApiErrorCode.outsideGeofence;
    return TaskStepScaffold(
      task: task,
      title: l10n.taskGoToCustomerTitle,
      content: [
        NavigationPanel(task: task),
        // The cash to collect comes before the address card so the notice
        // and the amount stay on screen above the action bar.
        if (task.isCod) ...[
          CodAmountChangedNotice(task: task),
          Container(
            key: const Key('cod-banner'),
            margin: const EdgeInsets.symmetric(vertical: 8),
            padding: const EdgeInsets.all(16),
            decoration: taskCodDecoration(),
            child: Row(
              children: [
                const TaskIconBadge(
                  icon: Icons.payments,
                  size: 44,
                  background: TaskPalette.card,
                  foreground: TaskPalette.onYellow,
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Text(
                    switch (codAmountText(task)) {
                      final amount? => l10n.taskCollectCash(amount),
                      null => l10n.codAmountMissing,
                    },
                    style: const TextStyle(
                      fontSize: 22,
                      color: TaskPalette.onYellow,
                      fontWeight: FontWeight.w800,
                    ),
                  ),
                ),
              ],
            ),
          ),
        ],
        // Pay later (collect nothing) or a payment to check with support.
        CollectionNotice(collection: CodRules.forTask(task)),
        if (customer != null)
          _PlaceCard(
            icon: Icons.person_pin_circle,
            title: customer.name,
            lines: [
              customer.address,
              if (customer.landmark != null)
                l10n.taskLandmark(customer.landmark!),
              for (final chip in customer.chips)
                switch (chip) {
                  DeliveryChip.dontRingBell => l10n.taskChipDontRingBell,
                  DeliveryChip.leaveAtDoor => l10n.taskChipLeaveAtDoor,
                  DeliveryChip.avoidCalling => l10n.taskChipAvoidCalling,
                },
              if (customer.instructions != null)
                l10n.taskInstructions(customer.instructions!),
            ],
          ),
      ],
      actions: PrimaryActionBar(
        // Navigate and Call in the sticky quick row (RD-07).
        quickRow: [
          if (customer != null)
            _NavigateButton(
              buttonKey: const Key('navigate-customer'),
              onPressed: () => openNavigation(
                context,
                ref,
                customer.location,
                customer.address,
              ),
            ),
          OutlinedButton.icon(
            key: const Key('call-customer'),
            onPressed: controller.callCustomer,
            icon: const Icon(Icons.call),
            label: Text(l10n.taskCallCustomer),
          ),
        ],
        exitLink: CantDeliverLink(
          onPressed: () => context.push(Routes.taskFail),
        ),
        buttonKey: const Key('task-arrived-customer'),
        label: l10n.taskArrivedCustomer,
        busy: state.busy != null,
        onPressed: controller.arrivedAtCustomer,
        errorKey: const Key('task-error'),
        error: taskStepError(
          context,
          state,
          action: TaskAction.arrivedCustomer,
        ),
        secondary: [
          if (outside)
            OutlinedButton(
              key: const Key('arrived-override'),
              onPressed: () => _override(context, ref),
              child: Text(l10n.arrivedOverride),
            ),
        ],
      ),
    );
  }
}

class _ReturnStep extends ConsumerWidget {
  const _ReturnStep({required this.task});

  final RiderTask task;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final state = ref.watch(taskFlowControllerProvider);
    final controller = ref.read(taskFlowControllerProvider.notifier);
    return TaskStepScaffold(
      task: task,
      title: l10n.taskReturnTitle,
      content: [
        Container(
          key: const Key('return-notice'),
          padding: const EdgeInsets.all(TaskSpace.pad),
          decoration: taskCardDecoration(
            color: TaskPalette.peach,
            shadow: false,
          ),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const TaskIconBadge(
                icon: Icons.assignment_return,
                size: 44,
                background: TaskPalette.card,
                foreground: TaskPalette.dangerText,
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      l10n.taskReturnBody,
                      style: const TextStyle(
                        fontSize: 18,
                        color: TaskPalette.text,
                      ),
                    ),
                    // Just at the door with a COD amount (fail-and-return.md
                    // §2): say so plainly.
                    if (task.isCod) ...[
                      const SizedBox(height: 8),
                      Text(
                        l10n.taskReturnNoCash,
                        key: const Key('return-no-cash'),
                        style: const TextStyle(
                          fontSize: 18,
                          fontWeight: FontWeight.w800,
                          color: TaskPalette.dangerText,
                        ),
                      ),
                    ],
                  ],
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 8),
        TaskMapSection(
          task: task,
          target: TaskMapTarget.store,
          section: 'return',
        ),
        const SizedBox(height: 8),
        _PlaceCard(
          icon: Icons.store,
          title: task.store.name,
          lines: [task.store.address],
        ),
        const SizedBox(height: 12),
        Text(
          l10n.taskReturnWaiting,
          key: const Key('return-waiting'),
          style: const TextStyle(
            fontSize: 16,
            color: TaskPalette.textSecondary,
          ),
        ),
      ],
      actions: PrimaryActionBar(
        quickRow: [
          _NavigateButton(
            buttonKey: const Key('navigate-store'),
            onPressed: () => openNavigation(
              context,
              ref,
              task.store.location,
              task.store.name,
            ),
          ),
        ],
        buttonKey: const Key('task-check'),
        label: l10n.taskCheckStatus,
        busy: state.refreshing,
        onPressed: controller.load,
      ),
    );
  }
}

/// The last step's answer was lost and the server no longer lists the task
/// (it may have been delivered). Neutral: check again, or ask support.
class _UnconfirmedScreen extends ConsumerWidget {
  const _UnconfirmedScreen();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final state = ref.watch(taskFlowControllerProvider);
    final controller = ref.read(taskFlowControllerProvider.notifier);
    final phone = ref.watch(launchControllerProvider).config?.support.phone;
    return PopScope(
      canPop: false,
      child: TaskEndView(
        icon: Icons.help_outline,
        tone: TaskEndTone.warning,
        title: l10n.taskUnconfirmedTitle,
        body: l10n.taskUnconfirmedBody,
        actions: [
          FilledButton(
            key: const Key('task-check'),
            onPressed: state.refreshing ? null : controller.load,
            child: Text(l10n.taskCheckStatus),
          ),
          if (phone != null && phone.trim().isNotEmpty)
            OutlinedButton.icon(
              key: const Key('call-support'),
              onPressed: () => ref
                  .read(urlOpenerProvider)
                  .open(Uri(scheme: 'tel', path: phone)),
              icon: const Icon(Icons.call),
              label: Text(l10n.callSupport),
            ),
          TextButton(
            key: const Key('task-done'),
            onPressed: controller.finish,
            child: Text(l10n.taskBackToOrders),
          ),
        ],
      ),
    );
  }
}

class _EndScreen extends StatelessWidget {
  const _EndScreen({
    required this.icon,
    required this.title,
    required this.body,
    required this.onDone,
    this.doneLabel,
    this.tone = TaskEndTone.neutral,
  });

  final IconData icon;
  final String title;
  final String body;
  final VoidCallback onDone;
  final String? doneLabel;
  final TaskEndTone tone;

  @override
  Widget build(BuildContext context) => PopScope(
    canPop: false,
    child: TaskEndView(
      icon: icon,
      title: title,
      body: body,
      tone: tone,
      actions: [
        FilledButton(
          key: const Key('task-done'),
          onPressed: onDone,
          child: Text(doneLabel ?? AppLocalizations.of(context).done),
        ),
      ],
    ),
  );
}

/// A store or customer: name 20 sp / 600, address lines 18 sp. Navigate and
/// Call live in the step's quick row, not in the card (RD-07).
class _PlaceCard extends StatelessWidget {
  const _PlaceCard({
    required this.icon,
    required this.title,
    required this.lines,
  });

  final IconData icon;
  final String title;
  final List<String> lines;

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.symmetric(vertical: 8),
      padding: const EdgeInsets.all(TaskSpace.pad),
      decoration: taskCardDecoration(),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              TaskIconBadge(icon: icon),
              const SizedBox(width: 14),
              Expanded(
                child: Text(
                  title,
                  style: const TextStyle(
                    fontSize: 20,
                    fontWeight: FontWeight.w800,
                    color: TaskPalette.text,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          for (final line in lines)
            Padding(
              padding: const EdgeInsets.only(bottom: 4),
              child: Text(
                line,
                style: const TextStyle(
                  fontSize: 18,
                  color: TaskPalette.text,
                  height: 1.3,
                ),
              ),
            ),
        ],
      ),
    );
  }
}

class _NavigateButton extends StatelessWidget {
  const _NavigateButton({required this.buttonKey, required this.onPressed});

  final Key buttonKey;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) => OutlinedButton.icon(
    key: buttonKey,
    onPressed: onPressed,
    icon: const Icon(Icons.navigation),
    label: Text(AppLocalizations.of(context).taskNavigate),
  );
}

/// "Can't deliver…" (task-step shell §1): a 48 dp text button with the
/// `report` icon, kept 24 dp away from the primary action.
class CantDeliverLink extends StatelessWidget {
  const CantDeliverLink({required this.onPressed, super.key});

  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) => TextButton.icon(
    key: const Key('task-cant-deliver'),
    style: TextButton.styleFrom(
      minimumSize: const Size.fromHeight(48),
      foregroundColor: TaskPalette.dangerText,
    ),
    onPressed: onPressed,
    icon: const Icon(Icons.report),
    label: Text(AppLocalizations.of(context).taskCantDeliver),
  );
}

/// "Store is packing: wait here" / "Ready for pickup" (pickup.md §3), in
/// words with an icon. Announced when it changes (the push arrives too).
class StoreStatusBanner extends StatelessWidget {
  const StoreStatusBanner({required this.progress, super.key});

  final StoreOrderProgress progress;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final ready = progress != StoreOrderProgress.packing;
    final (bg, fg, badgeBg, badgeFg) = ready
        ? (
            TaskPalette.brand,
            Colors.white,
            TaskPalette.yellow,
            TaskPalette.onYellow,
          )
        : (
            TaskPalette.cream,
            TaskPalette.onYellow,
            TaskPalette.card,
            TaskPalette.onYellow,
          );
    return Semantics(
      liveRegion: true,
      child: Container(
        key: const Key('task-store-progress'),
        margin: const EdgeInsets.only(top: 8),
        constraints: const BoxConstraints(minHeight: 64),
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
        decoration: BoxDecoration(
          color: bg,
          borderRadius: BorderRadius.circular(TaskRadius.card),
          boxShadow: ready ? taskShadow : null,
        ),
        child: Row(
          children: [
            TaskIconBadge(
              icon: ready ? Icons.inventory_2 : Icons.hourglass_top,
              size: 44,
              background: badgeBg,
              foreground: badgeFg,
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Text(
                ready ? l10n.taskOrderReady : l10n.taskOrderPacking,
                style: TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.w700,
                  color: fg,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Dev flavor with the fake only: plays the store and ops (packed, return
/// received, cancelled) so the flow can be walked through on a phone.
class _DevTaskTools extends ConsumerWidget {
  const _DevTaskTools();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final repository = ref.watch(taskRepositoryProvider);
    if (!ref.watch(appEnvProvider).showDevTools ||
        repository is! FakeTaskBackend) {
      return const SizedBox.shrink();
    }
    final l10n = AppLocalizations.of(context);
    final controller = ref.read(taskFlowControllerProvider.notifier);
    void act(void Function() change) {
      change();
      controller.load();
    }

    return Padding(
      padding: const EdgeInsets.only(top: 24),
      child: Wrap(
        spacing: 8,
        children: [
          TextButton(
            key: const Key('dev-packed'),
            onPressed: () => act(repository.markPacked),
            child: Text(l10n.devMarkPacked),
          ),
          TextButton(
            key: const Key('dev-cancel'),
            onPressed: () => act(repository.cancelOrder),
            child: Text(l10n.devCancelOrder),
          ),
          TextButton(
            key: const Key('dev-cod-changed'),
            onPressed: () => act(repository.changeCodAmount),
            child: Text(l10n.devCodAmountChanged),
          ),
          TextButton(
            key: const Key('dev-returned'),
            onPressed: () => act(repository.markReturned),
            child: Text(l10n.devReturnReceived),
          ),
        ],
      ),
    );
  }
}
