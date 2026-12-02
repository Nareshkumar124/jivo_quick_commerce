import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../app/launch_state.dart';
import '../../launch/domain/launch_config.dart';

/// The Home texts from the last loaded `config/app` (`home`); all null
/// (the app's own texts) until it loads. Rebuilds when the config reloads.
class HomeCopyNotifier extends Notifier<HomeCopy> {
  @override
  HomeCopy build() {
    final launch = ref.watch(launchStateProvider);
    void sync() {
      final value = launch.config?.home ?? const HomeCopy();
      if (value != state) state = value;
    }

    launch.addListener(sync);
    ref.onDispose(() => launch.removeListener(sync));
    return launch.config?.home ?? const HomeCopy();
  }
}

final homeCopyProvider = NotifierProvider<HomeCopyNotifier, HomeCopy>(
  HomeCopyNotifier.new,
);
