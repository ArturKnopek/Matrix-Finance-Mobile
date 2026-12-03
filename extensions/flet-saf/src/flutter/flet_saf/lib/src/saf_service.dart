import 'package:flet/flet.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

/// Pomost Flet (Python) -> kanał Androida „pl.matrixfinance/saf” (FletSafPlugin.java).
class SafService extends FletService {
  SafService({required super.control});

  static const MethodChannel _channel = MethodChannel('pl.matrixfinance/saf');

  @override
  void init() {
    super.init();
    control.addInvokeMethodListener(_invokeMethod);
  }

  Future<dynamic> _invokeMethod(String name, dynamic args) async {
    if (kIsWeb || defaultTargetPlatform != TargetPlatform.android) {
      throw Exception("Zapamiętane pliki działają tylko na Androidzie.");
    }
    final a = args is Map ? Map<String, dynamic>.from(args) : <String, dynamic>{};
    switch (name) {
      case "create":
        return await _channel.invokeMethod(
            "create", {"name": a["name"], "mime": a["mime"] ?? "application/octet-stream", "initial": a["initial"]});
      case "open":
        return await _channel.invokeMethod(
            "open", {
          "mimes": List<String>.from(a["mimes"] ?? const []),
          "write": a["write"] == true,
          "initial": a["initial"]
        });
      case "write":
        final data = a["data"];
        final Uint8List bytes =
            data is Uint8List ? data : Uint8List.fromList(List<int>.from(data as List));
        return await _channel.invokeMethod("write", {"uri": a["uri"], "data": bytes});
      case "read":
        return await _channel.invokeMethod("read", {"uri": a["uri"]});
      case "info":
        return await _channel.invokeMethod("info", {"uri": a["uri"]});
      case "release":
        return await _channel.invokeMethod("release", {"uri": a["uri"]});
      default:
        throw Exception("Unknown Saf method: $name");
    }
  }

  @override
  void dispose() {
    control.removeInvokeMethodListener(_invokeMethod);
    super.dispose();
  }
}
