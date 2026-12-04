package pl.matrixfinance.flet_saf;

import android.app.Activity;
import android.content.ContentResolver;
import android.content.Context;
import android.content.Intent;
import android.content.UriPermission;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.os.ParcelFileDescriptor;
import android.provider.DocumentsContract;
import android.provider.OpenableColumns;

import androidx.annotation.NonNull;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import io.flutter.embedding.engine.plugins.FlutterPlugin;
import io.flutter.embedding.engine.plugins.activity.ActivityAware;
import io.flutter.embedding.engine.plugins.activity.ActivityPluginBinding;
import io.flutter.plugin.common.MethodCall;
import io.flutter.plugin.common.MethodChannel;
import io.flutter.plugin.common.PluginRegistry;

/**
 * Zapamiętane pliki (Storage Access Framework): wybór / utworzenie dokumentu RAZ, trwałe uprawnienie
 * (takePersistableUriPermission), potem zapis i odczyt bez pytania — np. plik w OneDrive.
 */
public class FletSafPlugin implements FlutterPlugin, MethodChannel.MethodCallHandler, ActivityAware,
        PluginRegistry.ActivityResultListener {

    private static final String CHANNEL = "pl.matrixfinance/saf";
    private static final int REQ_CREATE = 47101;
    private static final int REQ_OPEN = 47102;

    private MethodChannel channel;
    private Context context;
    private ActivityPluginBinding activityBinding;
    private MethodChannel.Result pending;
    private boolean pendingWrite;
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private final Handler main = new Handler(Looper.getMainLooper());

    // ------------------------------------------------------------------ cykl życia

    @Override
    public void onAttachedToEngine(@NonNull FlutterPluginBinding binding) {
        context = binding.getApplicationContext();
        channel = new MethodChannel(binding.getBinaryMessenger(), CHANNEL);
        channel.setMethodCallHandler(this);
    }

    @Override
    public void onDetachedFromEngine(@NonNull FlutterPluginBinding binding) {
        if (channel != null) {
            channel.setMethodCallHandler(null);
        }
        channel = null;
    }

    @Override
    public void onAttachedToActivity(@NonNull ActivityPluginBinding binding) {
        activityBinding = binding;
        binding.addActivityResultListener(this);
    }

    @Override
    public void onDetachedFromActivityForConfigChanges() {
        onDetachedFromActivity();
    }

    @Override
    public void onReattachedToActivityForConfigChanges(@NonNull ActivityPluginBinding binding) {
        onAttachedToActivity(binding);
    }

    @Override
    public void onDetachedFromActivity() {
        if (activityBinding != null) {
            activityBinding.removeActivityResultListener(this);
        }
        activityBinding = null;
    }

    // ------------------------------------------------------------------ metody

    @Override
    public void onMethodCall(@NonNull MethodCall call, @NonNull MethodChannel.Result result) {
        switch (call.method) {
            case "create": {
                String name = call.argument("name");
                String mime = call.argument("mime");
                Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT);
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                intent.setType(mime != null ? mime : "application/octet-stream");
                if (name != null) {
                    intent.putExtra(Intent.EXTRA_TITLE, name);
                }
                putInitial(intent, call.argument("initial"));
                startPicker(intent, REQ_CREATE, true, result);
                break;
            }
            case "open": {
                List<String> mimes = call.argument("mimes");
                Boolean write = call.argument("write");
                Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                intent.setType("*/*");
                if (mimes != null && !mimes.isEmpty()) {
                    intent.putExtra(Intent.EXTRA_MIME_TYPES, mimes.toArray(new String[0]));
                }
                putInitial(intent, call.argument("initial"));
                startPicker(intent, REQ_OPEN, write != null && write, result);
                break;
            }
            case "write": {
                final String uri = call.argument("uri");
                final byte[] data = call.argument("data");
                io.execute(() -> {
                    try {
                        int size = writeBytes(Uri.parse(uri), data != null ? data : new byte[0]);
                        main.post(() -> result.success(size));
                    } catch (Exception e) {
                        main.post(() -> result.error("write_failed", describe(e), null));
                    }
                });
                break;
            }
            case "read": {
                final String uri = call.argument("uri");
                io.execute(() -> {
                    try {
                        byte[] data = readBytes(Uri.parse(uri));
                        main.post(() -> result.success(data));
                    } catch (Exception e) {
                        main.post(() -> result.error("read_failed", describe(e), null));
                    }
                });
                break;
            }
            case "info": {
                final String uri = call.argument("uri");
                io.execute(() -> {
                    try {
                        Map<String, Object> info = info(Uri.parse(uri));
                        main.post(() -> result.success(info));
                    } catch (Exception e) {
                        main.post(() -> result.error("info_failed", describe(e), null));
                    }
                });
                break;
            }
            case "release": {
                String uri = call.argument("uri");
                try {
                    context.getContentResolver().releasePersistableUriPermission(Uri.parse(uri),
                            Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
                } catch (Exception ignored) {
                    // uprawnienie mogło już wygasnąć
                }
                result.success(null);
                break;
            }
            default:
                result.notImplemented();
        }
    }

    /** Okno wyboru otwiera się w folderze wskazanego wcześniej pliku (np. Dysk Google › MatrixFinance). */
    private static void putInitial(Intent intent, String initial) {
        if (initial != null && !initial.isEmpty() && Build.VERSION.SDK_INT >= 26) {
            try {
                intent.putExtra(DocumentsContract.EXTRA_INITIAL_URI, Uri.parse(initial));
            } catch (Exception ignored) {
                // dostawca bez tej możliwości — okno otworzy się w ostatnim miejscu
            }
        }
    }

    private void startPicker(Intent intent, int requestCode, boolean write, MethodChannel.Result result) {
        if (pending != null) {
            result.error("busy", "Okno wyboru pliku jest już otwarte.", null);
            return;
        }
        Activity activity = activityBinding != null ? activityBinding.getActivity() : null;
        if (activity == null) {
            result.error("no_activity", "Aplikacja nie jest na pierwszym planie.", null);
            return;
        }
        int flags = Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION;
        if (write) {
            flags |= Intent.FLAG_GRANT_WRITE_URI_PERMISSION;
        }
        intent.addFlags(flags);
        pending = result;
        pendingWrite = write;
        try {
            activity.startActivityForResult(intent, requestCode);
        } catch (Exception e) {
            pending = null;
            result.error("picker_failed", describe(e), null);
        }
    }

    @Override
    public boolean onActivityResult(int requestCode, int resultCode, Intent data) {
        if (requestCode != REQ_CREATE && requestCode != REQ_OPEN) {
            return false;
        }
        MethodChannel.Result result = pending;
        pending = null;
        if (result == null) {
            return true;
        }
        if (resultCode != Activity.RESULT_OK || data == null || data.getData() == null) {
            result.success(null); // anulowano
            return true;
        }
        Uri uri = data.getData();
        ContentResolver resolver = context.getContentResolver();
        boolean persisted = false;
        int flags = Intent.FLAG_GRANT_READ_URI_PERMISSION
                | (pendingWrite ? Intent.FLAG_GRANT_WRITE_URI_PERMISSION : 0);
        try {
            resolver.takePersistableUriPermission(uri, flags);
            persisted = true;
        } catch (Exception e) {
            try { // dostawca bez trwałego zapisu — przynajmniej odczyt
                resolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION);
            } catch (Exception ignored) {
                // brak trwałych uprawnień: działa do zamknięcia aplikacji
            }
        }
        final boolean persistedFinal = persisted;
        io.execute(() -> {
            Map<String, Object> info;
            try {
                info = info(uri);
            } catch (Exception e) {
                info = new HashMap<>();
                info.put("uri", uri.toString());
                info.put("authority", uri.getAuthority());
            }
            info.put("persisted", persistedFinal);
            final Map<String, Object> out = info;
            main.post(() -> result.success(out));
        });
        return true;
    }

    // ------------------------------------------------------------------ pliki

    private int writeBytes(Uri uri, byte[] data) throws IOException {
        // Nadpisanie CAŁEGO pliku. Niektórzy dostawcy (np. OneDrive) nie obcinają pliku przy trybie "wt"/"w" —
        // krótszy zapis zostawiał wtedy na końcu resztę starej treści. Dlatego po zapisie plik jest obcinany
        // jawnie do długości danych (gdy dostawca daje zwykły plik; przy potoku obcięcie nie jest potrzebne).
        ContentResolver resolver = context.getContentResolver();
        ParcelFileDescriptor pfd = null;
        for (String mode : new String[]{"wt", "rwt", "w", "rw"}) {
            try {
                pfd = resolver.openFileDescriptor(uri, mode);
            } catch (Exception e) {
                pfd = null;
            }
            if (pfd != null) {
                break;
            }
        }
        if (pfd == null) {
            OutputStream os = null;
            try {
                os = resolver.openOutputStream(uri, "wt");
            } catch (Exception e) {
                os = null;
            }
            if (os == null) {
                os = resolver.openOutputStream(uri, "w");
            }
            if (os == null) {
                throw new IOException("Nie można otworzyć pliku do zapisu.");
            }
            try {
                os.write(data);
                os.flush();
            } finally {
                os.close();
            }
            return data.length;
        }
        ParcelFileDescriptor.AutoCloseOutputStream os = new ParcelFileDescriptor.AutoCloseOutputStream(pfd);
        try {
            os.write(data);
            os.flush();
            try {
                os.getChannel().truncate(data.length);
            } catch (Exception ignored) {
                // potok (nie zwykły plik) — dostawca sam zapisuje dokładnie to, co dostał
            }
            try {
                os.getFD().sync();
            } catch (Exception ignored) {
                // nie każdy deskryptor pozwala na sync
            }
        } finally {
            os.close(); // zamyka też pfd — dostawca dostaje sygnał „zapisano” (np. wysyłka do chmury)
        }
        return data.length;
    }

    private byte[] readBytes(Uri uri) throws IOException {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            try { // prośba do dostawcy (np. aplikacji dysku) o świeżą wersję pliku — jak „pociągnij, by odświeżyć”
                context.getContentResolver().refresh(uri, null, null);
            } catch (Exception ignored) {
                // dostawca bez odświeżania — odczyt tego, co ma
            }
        }
        InputStream is = context.getContentResolver().openInputStream(uri);
        if (is == null) {
            throw new IOException("Nie można otworzyć pliku do odczytu.");
        }
        try {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[65536];
            int n;
            while ((n = is.read(buf)) > 0) {
                out.write(buf, 0, n);
            }
            return out.toByteArray();
        } finally {
            is.close();
        }
    }

    private Map<String, Object> info(Uri uri) {
        Map<String, Object> m = new HashMap<>();
        m.put("uri", uri.toString());
        m.put("authority", uri.getAuthority());
        ContentResolver resolver = context.getContentResolver();
        try (Cursor c = resolver.query(uri, null, null, null, null)) {
            if (c != null && c.moveToFirst()) {
                int i = c.getColumnIndex(OpenableColumns.DISPLAY_NAME);
                if (i >= 0 && !c.isNull(i)) m.put("name", c.getString(i));
                i = c.getColumnIndex(OpenableColumns.SIZE);
                if (i >= 0 && !c.isNull(i)) m.put("size", c.getLong(i));
                i = c.getColumnIndex(DocumentsContract.Document.COLUMN_LAST_MODIFIED);
                if (i >= 0 && !c.isNull(i)) m.put("modified", c.getLong(i));
                i = c.getColumnIndex(DocumentsContract.Document.COLUMN_FLAGS);
                if (i >= 0 && !c.isNull(i)) {
                    int f = c.getInt(i);
                    m.put("flags", f);
                    m.put("supports_write", (f & DocumentsContract.Document.FLAG_SUPPORTS_WRITE) != 0);
                }
            }
        } catch (Exception e) {
            m.put("query_error", describe(e));
        }
        boolean canRead = false;
        boolean canWrite = false;
        for (UriPermission p : resolver.getPersistedUriPermissions()) {
            if (p.getUri().equals(uri)) {
                canRead = p.isReadPermission();
                canWrite = p.isWritePermission();
            }
        }
        m.put("can_read", canRead);
        m.put("can_write", canWrite);
        return m;
    }

    private static String describe(Exception e) {
        String msg = e.getMessage();
        return e.getClass().getSimpleName() + (msg != null ? ": " + msg : "");
    }
}
