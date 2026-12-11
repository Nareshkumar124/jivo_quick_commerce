# R8 keep rules for release builds. The Flutter Gradle plugin adds this file
# to every release build type automatically (next to its own rules).

# Razorpay Standard Checkout (razorpay_flutter -> com.razorpay:checkout).
# From Razorpay's Android integration docs: checkout runs in a WebView with a
# JavaScript bridge and calls back through onPayment* methods, all looked up
# by name, so R8 must not rename or remove them. Razorpay's
# "-optimizations !method/inlining/*" line is left out: R8 ignores
# -optimizations.
-keepclassmembers class * {
    @android.webkit.JavascriptInterface <methods>;
}
-keepattributes JavascriptInterface
-keepattributes *Annotation*
-dontwarn com.razorpay.**
-keep class com.razorpay.** { *; }
-keepclasseswithmembers class * {
    public void onPayment*(...);
}

# Flutter engine and plugins. The Flutter Gradle plugin adds its own rules;
# these cover plugin classes reached through the generated registrant and
# method channels.
-keep class io.flutter.** { *; }
-keep class io.flutter.plugins.** { *; }
-dontwarn io.flutter.embedding.**
# Deferred components are not used; the engine still references Play Core.
-dontwarn com.google.android.play.core.**

# Firebase Cloud Messaging (firebase_messaging): the background message
# service and receivers are started by name from the manifest.
-keep class io.flutter.plugins.firebase.** { *; }
-keep class com.google.firebase.** { *; }
-dontwarn com.google.firebase.**
-keep class com.google.android.gms.** { *; }
-dontwarn com.google.android.gms.**

# flutter_local_notifications: scheduled/actioned notifications are stored
# with Gson and restored by reflection.
-keep class com.dexterous.** { *; }
-keepattributes Signature
-keep class * extends com.google.gson.TypeAdapter
-keep class * implements com.google.gson.TypeAdapterFactory
-keep class * implements com.google.gson.JsonSerializer
-keep class * implements com.google.gson.JsonDeserializer
-keep class com.google.gson.reflect.TypeToken { *; }
-keep class * extends com.google.gson.reflect.TypeToken

# Google Maps (google_maps_flutter) and the platform geocoder.
-keep class com.google.android.gms.maps.** { *; }
-keep interface com.google.android.gms.maps.** { *; }
-keep class io.flutter.plugins.googlemaps.** { *; }

# Sentry (sentry_flutter): keeps names readable in native crash reports.
-keep class io.sentry.** { *; }
-dontwarn io.sentry.**

# SMS Retriever (OTP autofill) broadcast receivers are declared by name.
-keep class * extends android.content.BroadcastReceiver
