import 'package:flet/flet.dart';

import 'saf_service.dart';

class Extension extends FletExtension {
  @override
  FletService? createService(Control control) {
    switch (control.type) {
      case "Saf":
        return SafService(control: control);
      default:
        return null;
    }
  }
}
