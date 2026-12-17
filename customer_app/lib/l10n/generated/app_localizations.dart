import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:intl/intl.dart' as intl;

import 'app_localizations_en.dart';

// ignore_for_file: type=lint

/// Callers can lookup localized strings with an instance of AppLocalizations
/// returned by `AppLocalizations.of(context)`.
///
/// Applications need to include `AppLocalizations.delegate()` in their app's
/// `localizationDelegates` list, and the locales they support in the app's
/// `supportedLocales` list. For example:
///
/// ```dart
/// import 'generated/app_localizations.dart';
///
/// return MaterialApp(
///   localizationsDelegates: AppLocalizations.localizationsDelegates,
///   supportedLocales: AppLocalizations.supportedLocales,
///   home: MyApplicationHome(),
/// );
/// ```
///
/// ## Update pubspec.yaml
///
/// Please make sure to update your pubspec.yaml to include the following
/// packages:
///
/// ```yaml
/// dependencies:
///   # Internationalization support.
///   flutter_localizations:
///     sdk: flutter
///   intl: any # Use the pinned version from flutter_localizations
///
///   # Rest of dependencies
/// ```
///
/// ## iOS Applications
///
/// iOS applications define key application metadata, including supported
/// locales, in an Info.plist file that is built into the application bundle.
/// To configure the locales supported by your app, you’ll need to edit this
/// file.
///
/// First, open your project’s ios/Runner.xcworkspace Xcode workspace file.
/// Then, in the Project Navigator, open the Info.plist file under the Runner
/// project’s Runner folder.
///
/// Next, select the Information Property List item, select Add Item from the
/// Editor menu, then select Localizations from the pop-up menu.
///
/// Select and expand the newly-created Localizations item then, for each
/// locale your application supports, add a new item and select the locale
/// you wish to add from the pop-up menu in the Value field. This list should
/// be consistent with the languages listed in the AppLocalizations.supportedLocales
/// property.
abstract class AppLocalizations {
  AppLocalizations(String locale)
    : localeName = intl.Intl.canonicalizedLocale(locale.toString());

  final String localeName;

  static AppLocalizations of(BuildContext context) {
    return Localizations.of<AppLocalizations>(context, AppLocalizations)!;
  }

  static const LocalizationsDelegate<AppLocalizations> delegate =
      _AppLocalizationsDelegate();

  /// A list of this localizations delegate along with the default localizations
  /// delegates.
  ///
  /// Returns a list of localizations delegates containing this delegate along with
  /// GlobalMaterialLocalizations.delegate, GlobalCupertinoLocalizations.delegate,
  /// and GlobalWidgetsLocalizations.delegate.
  ///
  /// Additional delegates can be added by appending to this list in
  /// MaterialApp. This list does not have to be used at all if a custom list
  /// of delegates is preferred or required.
  static const List<LocalizationsDelegate<dynamic>> localizationsDelegates =
      <LocalizationsDelegate<dynamic>>[
        delegate,
        GlobalMaterialLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
      ];

  /// A list of this localizations delegate's supported locales.
  static const List<Locale> supportedLocales = <Locale>[Locale('en')];

  /// App name (task switcher title).
  ///
  /// In en, this message translates to:
  /// **'Jivo Quick Commerce'**
  String get appTitle;

  /// Brand name: what screen readers say for the Jivo logo.
  ///
  /// In en, this message translates to:
  /// **'Jivo'**
  String get brandName;

  /// Button that repeats a failed request.
  ///
  /// In en, this message translates to:
  /// **'Retry'**
  String get retry;

  /// Dismisses a dialog.
  ///
  /// In en, this message translates to:
  /// **'Cancel'**
  String get cancel;

  /// Primary button to go on.
  ///
  /// In en, this message translates to:
  /// **'Continue'**
  String get continueLabel;

  /// Saves a form.
  ///
  /// In en, this message translates to:
  /// **'Save'**
  String get save;

  /// Closes a screen or dialog.
  ///
  /// In en, this message translates to:
  /// **'Close'**
  String get close;

  /// Acknowledges a dialog.
  ///
  /// In en, this message translates to:
  /// **'OK'**
  String get ok;

  /// Splash status while the app config loads.
  ///
  /// In en, this message translates to:
  /// **'Getting things ready…'**
  String get splashChecking;

  /// Splash heading when start-up fails.
  ///
  /// In en, this message translates to:
  /// **'Can\'t reach Jivo'**
  String get splashFailedTitle;

  /// Global banner shown while the device is offline.
  ///
  /// In en, this message translates to:
  /// **'No internet connection'**
  String get offlineBanner;

  /// Second line of the offline banner (CA-02).
  ///
  /// In en, this message translates to:
  /// **'We\'ll update as soon as you\'re back online.'**
  String get offlineBannerHint;

  /// Snackbar when a refresh failed but the earlier content stays on screen (CA-03).
  ///
  /// In en, this message translates to:
  /// **'Couldn\'t refresh. Check your connection.'**
  String get refreshFailed;

  /// Onboarding slide 1 title.
  ///
  /// In en, this message translates to:
  /// **'Wellness, delivered'**
  String get onboardingTitle1;

  /// Onboarding slide 1 text.
  ///
  /// In en, this message translates to:
  /// **'Jivo oils, foods and essentials delivered to your door.'**
  String get onboardingBody1;

  /// Onboarding slide 2 title.
  ///
  /// In en, this message translates to:
  /// **'Straight from Jivo'**
  String get onboardingTitle2;

  /// Onboarding slide 2 text.
  ///
  /// In en, this message translates to:
  /// **'Genuine products, fresh stock, fair prices.'**
  String get onboardingBody2;

  /// Onboarding slide 3 title.
  ///
  /// In en, this message translates to:
  /// **'Track every order'**
  String get onboardingTitle3;

  /// Onboarding slide 3 text.
  ///
  /// In en, this message translates to:
  /// **'Follow your rider live until your order arrives.'**
  String get onboardingBody3;

  /// Skips the onboarding slides.
  ///
  /// In en, this message translates to:
  /// **'Skip'**
  String get onboardingSkip;

  /// Goes to the next onboarding slide.
  ///
  /// In en, this message translates to:
  /// **'Next'**
  String get onboardingNext;

  /// Ends onboarding on the last slide.
  ///
  /// In en, this message translates to:
  /// **'Get started'**
  String get onboardingStart;

  /// Force-update screen title.
  ///
  /// In en, this message translates to:
  /// **'Update required'**
  String get updateRequiredTitle;

  /// Force-update screen text.
  ///
  /// In en, this message translates to:
  /// **'This version of Jivo is no longer supported. Please update the app to continue.'**
  String get updateRequiredBody;

  /// Opens the store listing.
  ///
  /// In en, this message translates to:
  /// **'Update now'**
  String get updateNow;

  /// Dismissible prompt for an optional update.
  ///
  /// In en, this message translates to:
  /// **'A new version of Jivo is available.'**
  String get updateAvailable;

  /// Dismisses the optional update prompt.
  ///
  /// In en, this message translates to:
  /// **'Later'**
  String get later;

  /// Maintenance screen title.
  ///
  /// In en, this message translates to:
  /// **'We\'ll be back soon'**
  String get maintenanceTitle;

  /// Maintenance text when the server sends none.
  ///
  /// In en, this message translates to:
  /// **'Jivo is down for maintenance. Please try again in a little while.'**
  String get maintenanceDefaultBody;

  /// Re-checks whether maintenance is over.
  ///
  /// In en, this message translates to:
  /// **'Try again'**
  String get tryAgain;

  /// Shown when a store or policy link can't be opened.
  ///
  /// In en, this message translates to:
  /// **'Couldn\'t open the link.'**
  String get linkOpenFailed;

  /// Login screen heading.
  ///
  /// In en, this message translates to:
  /// **'Log in or sign up'**
  String get loginTitle;

  /// Login screen helper text.
  ///
  /// In en, this message translates to:
  /// **'Enter your mobile number to get an OTP.'**
  String get loginSubtitle;

  /// Phone number field label.
  ///
  /// In en, this message translates to:
  /// **'Mobile number'**
  String get phoneLabel;

  /// Country code shown before the phone field.
  ///
  /// In en, this message translates to:
  /// **'+91'**
  String get phonePrefix;

  /// Phone validation error.
  ///
  /// In en, this message translates to:
  /// **'Enter a valid 10-digit mobile number.'**
  String get phoneInvalid;

  /// Requests an OTP.
  ///
  /// In en, this message translates to:
  /// **'Get OTP'**
  String get getOtp;

  /// Consent text before the policy links.
  ///
  /// In en, this message translates to:
  /// **'By continuing, you agree to our'**
  String get consentPrefix;

  /// Link to the terms.
  ///
  /// In en, this message translates to:
  /// **'Terms of Service'**
  String get termsOfService;

  /// Link to the privacy policy.
  ///
  /// In en, this message translates to:
  /// **'Privacy Policy'**
  String get privacyPolicy;

  /// Link to the refund policy.
  ///
  /// In en, this message translates to:
  /// **'Refund Policy'**
  String get refundPolicy;

  /// Link to the delivery policy page (slug delivery-policy).
  ///
  /// In en, this message translates to:
  /// **'Delivery Policy'**
  String get deliveryPolicy;

  /// Link to the contact page (slug contact): company address, phone and email.
  ///
  /// In en, this message translates to:
  /// **'Contact Us'**
  String get contactUs;

  /// Link to the delete-account policy page (slug delete-account), on Account and the delete-account screen.
  ///
  /// In en, this message translates to:
  /// **'How account deletion works'**
  String get deleteAccountPolicyLink;

  /// Shown on login after the session ended.
  ///
  /// In en, this message translates to:
  /// **'Your session has expired. Please log in again.'**
  String get sessionExpired;

  /// OTP screen heading.
  ///
  /// In en, this message translates to:
  /// **'Verify your number'**
  String get otpTitle;

  /// OTP screen helper text.
  ///
  /// In en, this message translates to:
  /// **'Enter the {length}-digit OTP sent to {phone}'**
  String otpSentTo(int length, String phone);

  /// OTP field label.
  ///
  /// In en, this message translates to:
  /// **'OTP'**
  String get otpLabel;

  /// OTP validation error.
  ///
  /// In en, this message translates to:
  /// **'Enter the {length}-digit OTP.'**
  String otpIncomplete(int length);

  /// Verifies the OTP.
  ///
  /// In en, this message translates to:
  /// **'Verify'**
  String get verify;

  /// Countdown until the OTP can be resent.
  ///
  /// In en, this message translates to:
  /// **'Resend OTP in {seconds}s'**
  String resendIn(int seconds);

  /// Requests a new OTP.
  ///
  /// In en, this message translates to:
  /// **'Resend OTP'**
  String get resendOtp;

  /// Confirmation after a resend.
  ///
  /// In en, this message translates to:
  /// **'A new OTP has been sent.'**
  String get otpResent;

  /// Goes back to the phone screen.
  ///
  /// In en, this message translates to:
  /// **'Change number'**
  String get changeNumber;

  /// PERMISSION_DENIED on login.
  ///
  /// In en, this message translates to:
  /// **'This account is deactivated. Please contact support.'**
  String get accountDeactivated;

  /// Shown after logging in during the deletion grace period.
  ///
  /// In en, this message translates to:
  /// **'Welcome back! Your account deletion request has been cancelled.'**
  String get deletionCancelledNotice;

  /// Complete-profile heading.
  ///
  /// In en, this message translates to:
  /// **'Tell us about you'**
  String get completeProfileTitle;

  /// Complete-profile helper text.
  ///
  /// In en, this message translates to:
  /// **'We\'ll use your name for deliveries.'**
  String get completeProfileSubtitle;

  /// Name field label.
  ///
  /// In en, this message translates to:
  /// **'Full name'**
  String get nameLabel;

  /// Name validation error.
  ///
  /// In en, this message translates to:
  /// **'Please enter your name.'**
  String get nameRequired;

  /// Email field label.
  ///
  /// In en, this message translates to:
  /// **'Email (optional)'**
  String get emailLabel;

  /// Email validation error.
  ///
  /// In en, this message translates to:
  /// **'Enter a valid email address.'**
  String get emailInvalid;

  /// Email rejected by the server.
  ///
  /// In en, this message translates to:
  /// **'This email can\'t be used.'**
  String get emailCantBeUsed;

  /// Account screen title.
  ///
  /// In en, this message translates to:
  /// **'Account'**
  String get accountTitle;

  /// Opens the edit-profile screen.
  ///
  /// In en, this message translates to:
  /// **'Edit profile'**
  String get editProfile;

  /// Opens the address list.
  ///
  /// In en, this message translates to:
  /// **'Saved addresses'**
  String get addresses;

  /// Section with policy links.
  ///
  /// In en, this message translates to:
  /// **'Legal'**
  String get legal;

  /// App version in the account screen.
  ///
  /// In en, this message translates to:
  /// **'App version {version}'**
  String appVersion(String version);

  /// Logs out.
  ///
  /// In en, this message translates to:
  /// **'Log out'**
  String get logout;

  /// Logout confirmation question.
  ///
  /// In en, this message translates to:
  /// **'Log out of Jivo on this device?'**
  String get logoutConfirm;

  /// Opens the delete-account flow.
  ///
  /// In en, this message translates to:
  /// **'Delete account'**
  String get deleteAccount;

  /// Helper under the read-only phone field.
  ///
  /// In en, this message translates to:
  /// **'Your mobile number can\'t be changed.'**
  String get phoneNotEditable;

  /// Confirmation after saving the profile.
  ///
  /// In en, this message translates to:
  /// **'Profile updated.'**
  String get profileSaved;

  /// Account row that opens the referral screen. amount = the server's reward_amount, e.g. ₹90.
  ///
  /// In en, this message translates to:
  /// **'Refer & earn {amount}'**
  String referAndEarn(String amount);

  /// Account row that opens the referral screen while the reward is not known (loading, error, program paused).
  ///
  /// In en, this message translates to:
  /// **'Refer a friend'**
  String get referAFriend;

  /// No description provided for @referralStripGeneric.
  ///
  /// In en, this message translates to:
  /// **'Invite friends and earn rewards'**
  String get referralStripGeneric;

  /// Subtitle of the account referral row for a new customer who can still enter a code.
  ///
  /// In en, this message translates to:
  /// **'Got a friend\'s code? Enter it here'**
  String get referralEntryHaveCode;

  /// Referral screen title.
  ///
  /// In en, this message translates to:
  /// **'Refer & earn'**
  String get referralTitle;

  /// Referral screen headline. amount = reward_amount, e.g. ₹90.
  ///
  /// In en, this message translates to:
  /// **'Invite a friend, you both get {amount} off'**
  String referralHeadline(String amount);

  /// Label above the customer's own code.
  ///
  /// In en, this message translates to:
  /// **'Your referral code'**
  String get referralYourCode;

  /// Screen-reader label of the customer's code.
  ///
  /// In en, this message translates to:
  /// **'Your referral code: {code}'**
  String referralCodeSemantics(String code);

  /// Copies the referral code.
  ///
  /// In en, this message translates to:
  /// **'Copy'**
  String get referralCopy;

  /// Screen-reader label of the Copy button.
  ///
  /// In en, this message translates to:
  /// **'Copy your referral code'**
  String get referralCopyCodeSemantics;

  /// Snackbar after copying the code.
  ///
  /// In en, this message translates to:
  /// **'Code {code} copied'**
  String referralCodeCopied(String code);

  /// Copies the server's share message to the clipboard (no share sheet in v1).
  ///
  /// In en, this message translates to:
  /// **'Share invite'**
  String get referralShare;

  /// Snackbar after Share invite copied the share message.
  ///
  /// In en, this message translates to:
  /// **'Invite message copied. Paste it in WhatsApp or SMS to send it.'**
  String get referralShareCopied;

  /// Heading of the referral rules.
  ///
  /// In en, this message translates to:
  /// **'How it works'**
  String get referralHowItWorks;

  /// Referral rule 1.
  ///
  /// In en, this message translates to:
  /// **'Share your code with a friend who is new to Jivo.'**
  String get referralStep1;

  /// Referral rule 2.
  ///
  /// In en, this message translates to:
  /// **'They enter it before their first order.'**
  String get referralStep2;

  /// Referral rule 3. amount = reward_amount, days = reward_validity_days.
  ///
  /// In en, this message translates to:
  /// **'{days, plural, =1{When their first order is delivered, you both get {amount} off. Use it within 1 day.} other{When their first order is delivered, you both get {amount} off. Use it within {days} days.}}'**
  String referralStep3(String amount, int days);

  /// Added to rule 3 when reward_min_order_value is not zero.
  ///
  /// In en, this message translates to:
  /// **'Valid on orders of {amount} or more.'**
  String referralMinOrder(String amount);

  /// Referral stat: friends who entered the customer's code.
  ///
  /// In en, this message translates to:
  /// **'Friends joined'**
  String get referralFriendsJoined;

  /// Referral stat: friends whose first order was delivered (a reward each).
  ///
  /// In en, this message translates to:
  /// **'Rewards earned'**
  String get referralRewardsEarned;

  /// Under the stats when no friend has joined.
  ///
  /// In en, this message translates to:
  /// **'No friends have joined yet. Share your code to get started.'**
  String get referralNoFriendsYet;

  /// Shown instead of the code and Share when the program is off (is_enabled false).
  ///
  /// In en, this message translates to:
  /// **'Refer & earn is paused right now. Please check back later.'**
  String get referralPaused;

  /// Heading of the box where a new customer enters a friend's code; also the checkout card title.
  ///
  /// In en, this message translates to:
  /// **'Have a referral code?'**
  String get referralHaveCode;

  /// Under 'Have a referral code?' on the referral screen.
  ///
  /// In en, this message translates to:
  /// **'Enter a friend\'s code before your first order.'**
  String get referralHaveCodeHint;

  /// Label of the friend's code field.
  ///
  /// In en, this message translates to:
  /// **'Friend\'s code'**
  String get referralCodeLabel;

  /// Sends the friend's referral code.
  ///
  /// In en, this message translates to:
  /// **'Apply'**
  String get referralApply;

  /// Apply was tapped with an empty code field.
  ///
  /// In en, this message translates to:
  /// **'Enter your friend\'s code'**
  String get referralCodeRequired;

  /// Snackbar after the friend's code was accepted.
  ///
  /// In en, this message translates to:
  /// **'Code applied. You and your friend will each get {amount} off after your first delivery.'**
  String referralApplied(String amount);

  /// The friend's code the customer entered (masked by the server, e.g. AB**7P).
  ///
  /// In en, this message translates to:
  /// **'You joined with code {code}'**
  String referralJoinedWith(String code);

  /// Referral status PENDING.
  ///
  /// In en, this message translates to:
  /// **'You and your friend will each get {amount} off after your first delivery.'**
  String referralStatusPending(String amount);

  /// Referral status REWARDED.
  ///
  /// In en, this message translates to:
  /// **'Your {amount} reward is in your coupons. Pick it under Apply coupon in your cart.'**
  String referralStatusRewarded(String amount);

  /// Referral status VOID.
  ///
  /// In en, this message translates to:
  /// **'No reward for this code: Refer & earn was paused when your first order was delivered.'**
  String get referralStatusNoReward;

  /// Checkout card for a customer who can still enter a friend's code.
  ///
  /// In en, this message translates to:
  /// **'Enter it before you place this order. You and your friend each get {amount} off after it\'s delivered.'**
  String referralPromptBody(String amount);

  /// Checkout card button that opens the referral screen.
  ///
  /// In en, this message translates to:
  /// **'Enter code'**
  String get referralPromptAction;

  /// Tooltip of the button that hides the checkout referral card.
  ///
  /// In en, this message translates to:
  /// **'Close'**
  String get referralPromptDismiss;

  /// Empty state of the address list.
  ///
  /// In en, this message translates to:
  /// **'No saved addresses yet.'**
  String get addressesEmpty;

  /// Opens the address form.
  ///
  /// In en, this message translates to:
  /// **'Add address'**
  String get addAddress;

  /// Address form title when editing.
  ///
  /// In en, this message translates to:
  /// **'Edit address'**
  String get editAddress;

  /// Address form title when adding.
  ///
  /// In en, this message translates to:
  /// **'New address'**
  String get newAddress;

  /// Badge on the default address.
  ///
  /// In en, this message translates to:
  /// **'Default'**
  String get defaultAddress;

  /// Makes an address the default.
  ///
  /// In en, this message translates to:
  /// **'Set as default'**
  String get setAsDefault;

  /// Deletes an item.
  ///
  /// In en, this message translates to:
  /// **'Delete'**
  String get delete;

  /// Edits an item.
  ///
  /// In en, this message translates to:
  /// **'Edit'**
  String get edit;

  /// Address deletion confirmation.
  ///
  /// In en, this message translates to:
  /// **'Delete this address?'**
  String get deleteAddressConfirm;

  /// Address label.
  ///
  /// In en, this message translates to:
  /// **'Home'**
  String get labelHome;

  /// Address label.
  ///
  /// In en, this message translates to:
  /// **'Work'**
  String get labelWork;

  /// Address label.
  ///
  /// In en, this message translates to:
  /// **'Other'**
  String get labelOther;

  /// Custom label field.
  ///
  /// In en, this message translates to:
  /// **'Name this address (e.g. Mom\'s place)'**
  String get customLabel;

  /// Address field.
  ///
  /// In en, this message translates to:
  /// **'House / flat / floor'**
  String get houseLabel;

  /// Address field.
  ///
  /// In en, this message translates to:
  /// **'Building / street'**
  String get buildingStreetLabel;

  /// Address field.
  ///
  /// In en, this message translates to:
  /// **'Landmark (optional)'**
  String get landmarkLabel;

  /// Address field.
  ///
  /// In en, this message translates to:
  /// **'Area (optional)'**
  String get areaLabel;

  /// Address field.
  ///
  /// In en, this message translates to:
  /// **'City'**
  String get cityLabel;

  /// Address field.
  ///
  /// In en, this message translates to:
  /// **'State'**
  String get stateLabel;

  /// Address field.
  ///
  /// In en, this message translates to:
  /// **'PIN code'**
  String get pincodeLabel;

  /// PIN code validation error.
  ///
  /// In en, this message translates to:
  /// **'Enter a valid 6-digit PIN code.'**
  String get pincodeInvalid;

  /// Address field; defaults to the user.
  ///
  /// In en, this message translates to:
  /// **'Receiver\'s name'**
  String get receiverNameLabel;

  /// Address field; defaults to the user.
  ///
  /// In en, this message translates to:
  /// **'Receiver\'s mobile number'**
  String get receiverPhoneLabel;

  /// Generic required-field error.
  ///
  /// In en, this message translates to:
  /// **'This field is required.'**
  String get fieldRequired;

  /// Section heading in the address form.
  ///
  /// In en, this message translates to:
  /// **'Delivery location'**
  String get locationTitle;

  /// Captures the device location.
  ///
  /// In en, this message translates to:
  /// **'Use my current location'**
  String get useCurrentLocation;

  /// Shown once the device location is set.
  ///
  /// In en, this message translates to:
  /// **'Location captured'**
  String get locationCaptured;

  /// Shown until the location is captured.
  ///
  /// In en, this message translates to:
  /// **'We need your location to deliver to this address. Stand at the address and tap \"Use my current location\".'**
  String get locationNeeded;

  /// Address form (CA-07): opens the map picker when the address has no pin yet.
  ///
  /// In en, this message translates to:
  /// **'Set location on map'**
  String get setLocationOnMap;

  /// Map picker fallback opened from the address form: returns to that form.
  ///
  /// In en, this message translates to:
  /// **'Back to the form'**
  String get mapBackToForm;

  /// Address form: server says the pin is serviceable.
  ///
  /// In en, this message translates to:
  /// **'We deliver here.'**
  String get addressServiceableYes;

  /// Address form: pin not serviceable; saving is still allowed.
  ///
  /// In en, this message translates to:
  /// **'We don\'t deliver to this pin yet. You can still save the address.'**
  String get addressServiceableNo;

  /// Address form: serviceability check running.
  ///
  /// In en, this message translates to:
  /// **'Checking delivery for this pin…'**
  String get addressServiceableChecking;

  /// Serviceable but the store is closed; {when} is the store-closed text.
  ///
  /// In en, this message translates to:
  /// **'We deliver here. {when}'**
  String addressServiceableClosed(String when);

  /// Address form: area, city, state or PIN code came from the map.
  ///
  /// In en, this message translates to:
  /// **'Filled from the map. Check them before saving.'**
  String get addressPrefillNote;

  /// Dialog when leaving the address form with changes.
  ///
  /// In en, this message translates to:
  /// **'Discard this address?'**
  String get addressDiscardTitle;

  /// Discard dialog body.
  ///
  /// In en, this message translates to:
  /// **'What you typed will be lost.'**
  String get addressDiscardBody;

  /// Discard dialog: stay.
  ///
  /// In en, this message translates to:
  /// **'Keep editing'**
  String get addressKeepEditing;

  /// Discard dialog: leave.
  ///
  /// In en, this message translates to:
  /// **'Discard'**
  String get addressDiscard;

  /// Address form (CA-07): opens the map picker at the address's pin.
  ///
  /// In en, this message translates to:
  /// **'Adjust pin'**
  String get adjustPin;

  /// Address form without a map (CA-07): warning under "Use my current location".
  ///
  /// In en, this message translates to:
  /// **'Use this only when you are at this address now.'**
  String get gpsOnlyAtAddress;

  /// Address form (CA-07): why Save is disabled, with a map.
  ///
  /// In en, this message translates to:
  /// **'Set the delivery location on the map first.'**
  String get pinNeededMap;

  /// Address form (CA-07): why Save is disabled, without a map.
  ///
  /// In en, this message translates to:
  /// **'Set the delivery location first.'**
  String get pinNeededNoMap;

  /// Address switcher (CA-07): opens the address form with the selected pin.
  ///
  /// In en, this message translates to:
  /// **'Save this location as an address'**
  String get saveThisLocation;

  /// Location permission denied.
  ///
  /// In en, this message translates to:
  /// **'Location permission is off. Allow location access so we can find your address.'**
  String get locationDenied;

  /// Location permission permanently denied.
  ///
  /// In en, this message translates to:
  /// **'Location access is blocked for Jivo. Turn it on in Settings.'**
  String get locationDeniedForever;

  /// Location services disabled.
  ///
  /// In en, this message translates to:
  /// **'Your phone\'s location is turned off. Turn it on and try again.'**
  String get locationServicesOff;

  /// Location lookup failed or timed out.
  ///
  /// In en, this message translates to:
  /// **'We couldn\'t get your location. Please try again.'**
  String get locationFailed;

  /// Opens the system settings.
  ///
  /// In en, this message translates to:
  /// **'Open settings'**
  String get openSettings;

  /// Confirmation after saving an address.
  ///
  /// In en, this message translates to:
  /// **'Address saved.'**
  String get addressSaved;

  /// Delete-account screen title.
  ///
  /// In en, this message translates to:
  /// **'Delete account'**
  String get deleteAccountTitle;

  /// Explains the 30-day grace period.
  ///
  /// In en, this message translates to:
  /// **'Deleting your account signs you out on all devices. You have 30 days to change your mind: log in again within 30 days to restore it. After that, your personal data is permanently anonymised. Order and invoice records are kept without your personal details, as required by law.'**
  String get deleteAccountExplainer;

  /// Optional deletion reason.
  ///
  /// In en, this message translates to:
  /// **'Why are you leaving? (optional)'**
  String get deleteReasonLabel;

  /// Requests the delete-account OTP.
  ///
  /// In en, this message translates to:
  /// **'Send OTP to confirm'**
  String get sendOtpToConfirm;

  /// Delete-account OTP helper text.
  ///
  /// In en, this message translates to:
  /// **'Enter the OTP sent to {phone} to confirm.'**
  String deleteOtpSentTo(String phone);

  /// Confirms deletion.
  ///
  /// In en, this message translates to:
  /// **'Delete my account'**
  String get deleteMyAccount;

  /// Dialog after deletion.
  ///
  /// In en, this message translates to:
  /// **'Account deleted'**
  String get accountDeletedTitle;

  /// Dialog after deletion with the anonymisation date.
  ///
  /// In en, this message translates to:
  /// **'Your account is scheduled for deletion. Log in again before {date} to restore it.'**
  String accountDeletedBody(String date);

  /// PERMISSION_DENIED on account deletion (staff accounts).
  ///
  /// In en, this message translates to:
  /// **'This account can\'t be deleted from the app. Please contact support.'**
  String get staffCannotDelete;

  /// Bottom tab: home.
  ///
  /// In en, this message translates to:
  /// **'Home'**
  String get tabHome;

  /// Bottom tab and screen title: category tree.
  ///
  /// In en, this message translates to:
  /// **'Categories'**
  String get tabCategories;

  /// Bottom tab: previously bought items.
  ///
  /// In en, this message translates to:
  /// **'Order again'**
  String get tabOrderAgain;

  /// Bottom tab: account.
  ///
  /// In en, this message translates to:
  /// **'Account'**
  String get tabAccount;

  /// Button on a product tile that adds one unit to the cart.
  ///
  /// In en, this message translates to:
  /// **'ADD'**
  String get addToCart;

  /// Screen-reader label of the quantity box that replaced the minus/plus stepper; tapping it opens the Enter quantity dialog.
  ///
  /// In en, this message translates to:
  /// **'Quantity {count}, tap to change'**
  String quantityBoxLabel(int count);

  /// Screen reader: a cart change is still running (CA-17 spinner).
  ///
  /// In en, this message translates to:
  /// **'Updating quantity'**
  String get updatingQuantity;

  /// Screen-reader label of the ADD button.
  ///
  /// In en, this message translates to:
  /// **'Add {name} to cart'**
  String addToCartSemantics(String name);

  /// Title of the dialog that lets the customer type a quantity instead of tapping + many times.
  ///
  /// In en, this message translates to:
  /// **'Enter quantity'**
  String get typeQuantityTitle;

  /// Label of the digits-only quantity field.
  ///
  /// In en, this message translates to:
  /// **'Quantity'**
  String get typeQuantityField;

  /// Helper text under the quantity field.
  ///
  /// In en, this message translates to:
  /// **'0 removes it from the cart'**
  String get typeQuantityHint;

  /// Inline error: the quantity field is empty.
  ///
  /// In en, this message translates to:
  /// **'Enter a quantity'**
  String get typeQuantityEmpty;

  /// Dialog button that sets the typed quantity in the cart.
  ///
  /// In en, this message translates to:
  /// **'Update'**
  String get typeQuantityUpdate;

  /// Shown when plus is tapped at the cap min(stock, max per order).
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{You can add only 1 of this item} other{You can add up to {count} of this item}}'**
  String maxQtyReached(int count);

  /// Label on a product that the store can't sell now.
  ///
  /// In en, this message translates to:
  /// **'Out of stock'**
  String get outOfStock;

  /// Low-stock label on a product.
  ///
  /// In en, this message translates to:
  /// **'Only {count} left'**
  String onlyLeft(int count);

  /// Product tile hint near ADD when the variant's min_qty_per_order is above 1; ADD adds this many at once.
  ///
  /// In en, this message translates to:
  /// **'Min {count}'**
  String minQtyShort(int count);

  /// Hint near the stepper on product detail, the variant picker and cart lines when min_qty_per_order is above 1.
  ///
  /// In en, this message translates to:
  /// **'Minimum {count} per order'**
  String minQtyPerOrder(int count);

  /// Discount badge, percent from the server.
  ///
  /// In en, this message translates to:
  /// **'{percent}% OFF'**
  String discountOff(int percent);

  /// Screen-reader text for the struck-out MRP.
  ///
  /// In en, this message translates to:
  /// **'MRP {price}'**
  String mrpSemantics(String price);

  /// Screen-reader text for the selling price.
  ///
  /// In en, this message translates to:
  /// **'Price {price}'**
  String priceSemantics(String price);

  /// Screen-reader label of the green veg mark.
  ///
  /// In en, this message translates to:
  /// **'Vegetarian'**
  String get vegMark;

  /// Screen-reader label of the brown non-veg mark.
  ///
  /// In en, this message translates to:
  /// **'Non-vegetarian'**
  String get nonVegMark;

  /// Item count on the floating cart bar.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{1 item} other{{count} items}}'**
  String cartItems(int count);

  /// Floating cart bar action.
  ///
  /// In en, this message translates to:
  /// **'View cart'**
  String get viewCart;

  /// Delivery promise from the server's ETA. duration = formatDeliveryPromise, e.g. 24 hours.
  ///
  /// In en, this message translates to:
  /// **'Delivery in {duration}'**
  String deliveryIn(String duration);

  /// Delivery promise under an hour, e.g. 14 min.
  ///
  /// In en, this message translates to:
  /// **'{n} min'**
  String etaDurationMinutes(int n);

  /// Delivery promise under 48 hours, e.g. 24 hours.
  ///
  /// In en, this message translates to:
  /// **'{n, plural, =1{1 hour} other{{n} hours}}'**
  String etaDurationHours(int n);

  /// Delivery promise of 48 hours or more, e.g. 3 days.
  ///
  /// In en, this message translates to:
  /// **'{n, plural, =1{1 day} other{{n} days}}'**
  String etaDurationDays(int n);

  /// Arrival time when the order arrives today (IST).
  ///
  /// In en, this message translates to:
  /// **'Today, {time}'**
  String arrivalToday(String time);

  /// Arrival time when the order arrives tomorrow (IST).
  ///
  /// In en, this message translates to:
  /// **'Tomorrow, {time}'**
  String arrivalTomorrow(String time);

  /// Arrival time on a later day (IST), e.g. Tue, 8 Dec, 5:00 pm.
  ///
  /// In en, this message translates to:
  /// **'{date}, {time}'**
  String arrivalOnDate(String date, String time);

  /// Home header and location screen title when no location is chosen.
  ///
  /// In en, this message translates to:
  /// **'Select delivery location'**
  String get selectLocation;

  /// Home header while serviceability loads.
  ///
  /// In en, this message translates to:
  /// **'Checking delivery…'**
  String get checkingDelivery;

  /// Home header when the location is not serviceable.
  ///
  /// In en, this message translates to:
  /// **'Not delivering here'**
  String get notDeliveringHere;

  /// Screen-reader hint of the home header address.
  ///
  /// In en, this message translates to:
  /// **'Change delivery location'**
  String get changeLocationSemantics;

  /// Home search bar placeholder.
  ///
  /// In en, this message translates to:
  /// **'Search products'**
  String get searchHint;

  /// Home search field placeholder. Only water is sold now (user, 2026-11-25).
  ///
  /// In en, this message translates to:
  /// **'Search water'**
  String get homeSearchHint;

  /// Home section title: the compact category row (categories from GET /home/).
  ///
  /// In en, this message translates to:
  /// **'Shop by category'**
  String get homeCategories;

  /// Screen-reader label of the minus button on a home product card stepper.
  ///
  /// In en, this message translates to:
  /// **'Decrease {name}'**
  String decreaseQuantitySemantics(String name);

  /// Screen-reader label of the plus button on a home product card stepper.
  ///
  /// In en, this message translates to:
  /// **'Increase {name}'**
  String increaseQuantitySemantics(String name);

  /// Home section title: every product of the store.
  ///
  /// In en, this message translates to:
  /// **'All products'**
  String get allProducts;

  /// Full-screen banner button for a category, collection, product or web link.
  ///
  /// In en, this message translates to:
  /// **'Shop now'**
  String get shopNow;

  /// Full-screen banner button for the referral banner.
  ///
  /// In en, this message translates to:
  /// **'Refer now'**
  String get referNow;

  /// Tooltip of the full-screen banner close button.
  ///
  /// In en, this message translates to:
  /// **'Close'**
  String get closeBanner;

  /// Unit after the price on a product card.
  ///
  /// In en, this message translates to:
  /// **'/carton'**
  String get perCarton;

  /// Product card gold label: the last volume price from the server's price_tiers.
  ///
  /// In en, this message translates to:
  /// **'{price} at {count}+ cartons'**
  String bulkPriceFrom(String price, int count);

  /// Home section title: buy-again rail.
  ///
  /// In en, this message translates to:
  /// **'Previously bought'**
  String get previouslyBought;

  /// Opens the full list of a home section.
  ///
  /// In en, this message translates to:
  /// **'See all'**
  String get seeAll;

  /// Home empty state.
  ///
  /// In en, this message translates to:
  /// **'Nothing to show here yet. Pull down to refresh.'**
  String get homeEmpty;

  /// Home when no location is chosen.
  ///
  /// In en, this message translates to:
  /// **'Choose a delivery location to see what\'s in stock near you.'**
  String get homeNeedsLocation;

  /// Coming-soon banner headline when the location is not serviceable (home and the not-serviceable screen).
  ///
  /// In en, this message translates to:
  /// **'We\'re coming to your area soon!'**
  String get comingSoonTitle;

  /// Coming-soon banner text when the server sends no message for a location it doesn't serve (the server's message, managed from the admin, is shown instead when there is one).
  ///
  /// In en, this message translates to:
  /// **'We don\'t deliver to this location yet, but we\'re growing fast. We\'ll start here soon.'**
  String get comingSoonBody;

  /// Button that opens the location picker.
  ///
  /// In en, this message translates to:
  /// **'Change location'**
  String get changeLocation;

  /// Store-closed banner with the opening time (IST).
  ///
  /// In en, this message translates to:
  /// **'Store closed. Opens at {time}. You can browse; checkout opens then.'**
  String storeClosedOpensAt(String time);

  /// Store-closed banner without an opening time.
  ///
  /// In en, this message translates to:
  /// **'Store closed right now. You can still browse.'**
  String get storeClosed;

  /// Screen-reader label of a home banner.
  ///
  /// In en, this message translates to:
  /// **'Offer: {title}'**
  String bannerSemantics(String title);

  /// Left-rail entry that shows the whole category.
  ///
  /// In en, this message translates to:
  /// **'All'**
  String get allInCategory;

  /// Categories empty state.
  ///
  /// In en, this message translates to:
  /// **'No categories yet.'**
  String get categoriesEmpty;

  /// Sort sheet title.
  ///
  /// In en, this message translates to:
  /// **'Sort by'**
  String get sortBy;

  /// Sort button on the product list.
  ///
  /// In en, this message translates to:
  /// **'Sort: {option}'**
  String sortButton(String option);

  /// Sort option.
  ///
  /// In en, this message translates to:
  /// **'Relevance'**
  String get sortRelevance;

  /// Sort option.
  ///
  /// In en, this message translates to:
  /// **'Price: low to high'**
  String get sortPriceLowHigh;

  /// Sort option.
  ///
  /// In en, this message translates to:
  /// **'Price: high to low'**
  String get sortPriceHighLow;

  /// Sort option.
  ///
  /// In en, this message translates to:
  /// **'Discount'**
  String get sortDiscount;

  /// Product list empty state.
  ///
  /// In en, this message translates to:
  /// **'No products here yet.'**
  String get productsEmpty;

  /// Footer of a product grid when the next page fails.
  ///
  /// In en, this message translates to:
  /// **'Couldn\'t load more products.'**
  String get loadMoreFailed;

  /// Collection page empty state.
  ///
  /// In en, this message translates to:
  /// **'No products in this collection yet.'**
  String get collectionEmpty;

  /// Order again tab empty state.
  ///
  /// In en, this message translates to:
  /// **'Items you order will show up here so you can buy them again quickly.'**
  String get orderAgainEmpty;

  /// Product detail when the product does not exist.
  ///
  /// In en, this message translates to:
  /// **'This product isn\'t available.'**
  String get productNotFound;

  /// Product detail: variant chips heading.
  ///
  /// In en, this message translates to:
  /// **'Pack size'**
  String get packSize;

  /// Savings from the server, formatted in rupees.
  ///
  /// In en, this message translates to:
  /// **'You save {amount}'**
  String youSave(String amount);

  /// Product detail section.
  ///
  /// In en, this message translates to:
  /// **'Highlights'**
  String get highlights;

  /// Product detail section.
  ///
  /// In en, this message translates to:
  /// **'Description'**
  String get description;

  /// Product detail section: label information.
  ///
  /// In en, this message translates to:
  /// **'Product information'**
  String get productInfo;

  /// Product information row.
  ///
  /// In en, this message translates to:
  /// **'Ingredients'**
  String get ingredients;

  /// Product information: nutrition table title.
  ///
  /// In en, this message translates to:
  /// **'Nutrition information'**
  String get nutritionInfo;

  /// Product information row.
  ///
  /// In en, this message translates to:
  /// **'Shelf life'**
  String get shelfLife;

  /// Product information row.
  ///
  /// In en, this message translates to:
  /// **'Storage'**
  String get storageInfo;

  /// Product information row.
  ///
  /// In en, this message translates to:
  /// **'Country of origin'**
  String get countryOfOrigin;

  /// Product information row.
  ///
  /// In en, this message translates to:
  /// **'Manufactured by'**
  String get manufacturedBy;

  /// Product information row.
  ///
  /// In en, this message translates to:
  /// **'Marketed by'**
  String get marketedBy;

  /// Product information row.
  ///
  /// In en, this message translates to:
  /// **'FSSAI licence no.'**
  String get fssaiLicence;

  /// Product detail rail.
  ///
  /// In en, this message translates to:
  /// **'Similar products'**
  String get similarProducts;

  /// Screen-reader label of a product gallery image.
  ///
  /// In en, this message translates to:
  /// **'Image {index} of {count}. Double tap to zoom.'**
  String galleryImage(int index, int count);

  /// Search field placeholder.
  ///
  /// In en, this message translates to:
  /// **'Search products'**
  String get searchFieldHint;

  /// Tooltip of the button that clears the search field.
  ///
  /// In en, this message translates to:
  /// **'Clear search'**
  String get clearSearch;

  /// Search section title.
  ///
  /// In en, this message translates to:
  /// **'Recent searches'**
  String get recentSearches;

  /// Clears the recent searches.
  ///
  /// In en, this message translates to:
  /// **'Clear'**
  String get clearRecentSearches;

  /// Search section title.
  ///
  /// In en, this message translates to:
  /// **'Trending'**
  String get trendingSearches;

  /// Search when the typeahead fails.
  ///
  /// In en, this message translates to:
  /// **'Couldn\'t load suggestions.'**
  String get suggestionsFailed;

  /// Search results empty state.
  ///
  /// In en, this message translates to:
  /// **'No results for \"{query}\"'**
  String noResults(String query);

  /// Search results empty state: trending suggestions follow.
  ///
  /// In en, this message translates to:
  /// **'Try one of these:'**
  String get noResultsTry;

  /// Location screen heading.
  ///
  /// In en, this message translates to:
  /// **'Where should we deliver?'**
  String get locationPrompt;

  /// Detects the device location to pick the delivery location.
  ///
  /// In en, this message translates to:
  /// **'Use current location'**
  String get detectLocation;

  /// Opens the map pin picker.
  ///
  /// In en, this message translates to:
  /// **'Pick on map'**
  String get pickOnMap;

  /// Title of a delivery location detected by GPS.
  ///
  /// In en, this message translates to:
  /// **'Current location'**
  String get currentLocationTitle;

  /// Title of a delivery location picked on the map.
  ///
  /// In en, this message translates to:
  /// **'Pinned location'**
  String get pinnedLocationTitle;

  /// Dialog when the new location has a different store.
  ///
  /// In en, this message translates to:
  /// **'Change delivery location?'**
  String get storeChangeTitle;

  /// Dialog body: stock and prices are per store.
  ///
  /// In en, this message translates to:
  /// **'A different store delivers to this location, so your cart will be cleared.'**
  String get storeChangeBody;

  /// Confirms the store change.
  ///
  /// In en, this message translates to:
  /// **'Change and clear cart'**
  String get storeChangeConfirm;

  /// Map pin picker title.
  ///
  /// In en, this message translates to:
  /// **'Pick location on map'**
  String get mapPickerTitle;

  /// Map pin picker hint.
  ///
  /// In en, this message translates to:
  /// **'Move the map to place the pin on your door.'**
  String get mapPickerHint;

  /// Map pin picker preview when reverse geocoding found no address.
  ///
  /// In en, this message translates to:
  /// **'Pin at {lat}, {lng}'**
  String pinCoordinates(String lat, String lng);

  /// Map pin picker while the address under the pin loads.
  ///
  /// In en, this message translates to:
  /// **'Finding the address…'**
  String get findingAddress;

  /// Confirms the pinned location.
  ///
  /// In en, this message translates to:
  /// **'Confirm location'**
  String get confirmLocation;

  /// Tooltip: centres the map on the device location.
  ///
  /// In en, this message translates to:
  /// **'Go to my location'**
  String get locateMe;

  /// Fallback when the build has no Maps key.
  ///
  /// In en, this message translates to:
  /// **'Map isn\'t available'**
  String get mapUnavailableTitle;

  /// Fallback when the build has no Maps key.
  ///
  /// In en, this message translates to:
  /// **'Use your current location, or enter the address by hand.'**
  String get mapUnavailableBody;

  /// Opens the address form.
  ///
  /// In en, this message translates to:
  /// **'Enter address manually'**
  String get enterAddressManually;

  /// Not-serviceable screen text.
  ///
  /// In en, this message translates to:
  /// **'Jivo is growing fast. Tap Notify me and we\'ll tell you when we deliver here.'**
  String get notServiceableBody;

  /// Saves interest in an unserviced location.
  ///
  /// In en, this message translates to:
  /// **'Notify me'**
  String get notifyMe;

  /// After Notify me succeeds.
  ///
  /// In en, this message translates to:
  /// **'Thanks! We\'ll let you know when we start delivering here.'**
  String get notifyMeDone;

  /// Goes back to pick another location.
  ///
  /// In en, this message translates to:
  /// **'Try another address'**
  String get tryAnotherAddress;

  /// Tile caption when a product has several pack sizes.
  ///
  /// In en, this message translates to:
  /// **'{variant} · {count} options'**
  String variantOptions(String variant, int count);

  /// Unit price for comparison, e.g. ₹24.90/100 ml.
  ///
  /// In en, this message translates to:
  /// **'{amount}/{per}'**
  String unitPrice(String amount, String per);

  /// Product page and variant picker: heading of the volume (slab) price table from the server's price_tiers.
  ///
  /// In en, this message translates to:
  /// **'Wholesale rates (per carton)'**
  String get wholesaleRatesTitle;

  /// Rate table row: a range of boxes in the whole order, e.g. 5–24 boxes. to = the next tier's minimum - 1.
  ///
  /// In en, this message translates to:
  /// **'{from}–{to} cartons'**
  String priceTierRange(int from, int to);

  /// Rate table row when a tier covers a single count of boxes.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{1 carton} other{{count} cartons}}'**
  String priceTierExactly(int count);

  /// Rate table's last row: this many boxes or more, e.g. 250+ boxes.
  ///
  /// In en, this message translates to:
  /// **'{from}+ cartons'**
  String priceTierFrom(int from);

  /// Compact rate chip in the variant picker, e.g. 5–24.
  ///
  /// In en, this message translates to:
  /// **'{from}–{to}'**
  String priceTierRangeShort(int from, int to);

  /// Compact rate chip in the variant picker: the top tier, e.g. 250+.
  ///
  /// In en, this message translates to:
  /// **'{from}+'**
  String priceTierFromShort(int from);

  /// Compact rate chip in the variant picker, e.g. 5–24: ₹90.
  ///
  /// In en, this message translates to:
  /// **'{range}: {price}'**
  String priceTierChip(String range, String price);

  /// Screen-reader label of one rate table row, e.g. 5–24 boxes: ₹90 per box.
  ///
  /// In en, this message translates to:
  /// **'{range}: {price} per carton'**
  String priceTierRowSemantics(String range, String price);

  /// Under the rate table: the tier is chosen by all tiered items in the order together.
  ///
  /// In en, this message translates to:
  /// **'Price depends on total cartons in your order (all sizes)'**
  String get priceTierNote;

  /// Home header when the store is closed (no ETA).
  ///
  /// In en, this message translates to:
  /// **'Store closed'**
  String get storeClosedHeadline;

  /// Store-closed banner when it opens tomorrow (IST).
  ///
  /// In en, this message translates to:
  /// **'Store closed. Opens tomorrow at {time}. You can browse; checkout opens then.'**
  String storeClosedOpensTomorrow(String time);

  /// Product information row.
  ///
  /// In en, this message translates to:
  /// **'Imported by'**
  String get importedBy;

  /// Product information row.
  ///
  /// In en, this message translates to:
  /// **'Consumer care'**
  String get consumerCare;

  /// Shown instead of ADD in builds without a cart yet (staging/prod before Phase 3).
  ///
  /// In en, this message translates to:
  /// **'Cart coming soon'**
  String get cartComingSoonLabel;

  /// Flag on a saved address outside every delivery area.
  ///
  /// In en, this message translates to:
  /// **'Not serviceable'**
  String get addressNotServiceable;

  /// Cart screen title.
  ///
  /// In en, this message translates to:
  /// **'Cart'**
  String get cartTitle;

  /// Empty cart message.
  ///
  /// In en, this message translates to:
  /// **'Your cart is empty. Add a few Jivo favourites to get started.'**
  String get cartEmpty;

  /// Empty cart action: goes to Home.
  ///
  /// In en, this message translates to:
  /// **'Start shopping'**
  String get startShopping;

  /// Heading of the delivery address card.
  ///
  /// In en, this message translates to:
  /// **'Deliver to'**
  String get deliverTo;

  /// Opens the address switcher from the cart or checkout.
  ///
  /// In en, this message translates to:
  /// **'Change'**
  String get changeAddress;

  /// Shown when the delivery location is a pin without a saved address (orders need address_id).
  ///
  /// In en, this message translates to:
  /// **'Save this location as an address, or choose a saved one, to place the order.'**
  String get chooseSavedAddress;

  /// Opens the address switcher to choose a saved address.
  ///
  /// In en, this message translates to:
  /// **'Select address'**
  String get selectAddress;

  /// Tooltip/screen-reader label of a cart line's remove button.
  ///
  /// In en, this message translates to:
  /// **'Remove {name}'**
  String removeItem(String name);

  /// Cart line flag: fewer units in stock than in the cart.
  ///
  /// In en, this message translates to:
  /// **'Only {count} available'**
  String onlyAvailable(int count);

  /// Fix action on a cart line with reduced stock.
  ///
  /// In en, this message translates to:
  /// **'Update to {count}'**
  String updateQuantityTo(int count);

  /// Cart line flag MIN_QTY_REQUIRED: the line is below the variant's minimum per order (e.g. the minimum was raised).
  ///
  /// In en, this message translates to:
  /// **'Order at least {count}'**
  String minQtyLineIssue(int count);

  /// Fix action on an unavailable cart line; removes a coupon.
  ///
  /// In en, this message translates to:
  /// **'Remove'**
  String get removeAction;

  /// Banner above flagged cart lines (stock re-validation).
  ///
  /// In en, this message translates to:
  /// **'Some items changed since you added them. Fix them to continue.'**
  String get cartProblemsBanner;

  /// Under a cart line whose store price changed since the customer last set its quantity (previous_selling_price, CA-19). Neutral: a store switch can cause it too. Both prices are the server's.
  ///
  /// In en, this message translates to:
  /// **'Price changed: was {before}, now {now}'**
  String cartLinePriceChanged(String before, String now);

  /// Cart notice above the bill when lines carry previous_selling_price (CA-19). Must not imply a mistake.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{The price of 1 item has changed since you last saw it. The bill uses today\'s prices.} other{Prices of {count} items have changed since you last saw them. The bill uses today\'s prices.}}'**
  String cartPricesChangedSummary(int count);

  /// Upsell nudge; the amount comes from the server.
  ///
  /// In en, this message translates to:
  /// **'Add {amount} more for FREE delivery'**
  String freeDeliveryNudge(String amount);

  /// Opens the coupon sheet.
  ///
  /// In en, this message translates to:
  /// **'Apply coupon'**
  String get applyCoupon;

  /// Applied coupon row title.
  ///
  /// In en, this message translates to:
  /// **'{code} applied'**
  String couponApplied(String code);

  /// Applied coupon saving (server value).
  ///
  /// In en, this message translates to:
  /// **'You save {amount}'**
  String couponSaves(String amount);

  /// Applied coupon that became ineligible.
  ///
  /// In en, this message translates to:
  /// **'{code} no longer applies to this cart'**
  String couponNoLongerApplies(String code);

  /// Coupon sheet title.
  ///
  /// In en, this message translates to:
  /// **'Coupons'**
  String get couponsTitle;

  /// Coupon code field label.
  ///
  /// In en, this message translates to:
  /// **'Coupon code'**
  String get couponCodeLabel;

  /// Applies a coupon code.
  ///
  /// In en, this message translates to:
  /// **'Apply'**
  String get couponApply;

  /// Screen-reader label of a coupon's Apply button.
  ///
  /// In en, this message translates to:
  /// **'Apply coupon {code}'**
  String couponApplySemantics(String code);

  /// Coupon sheet empty state.
  ///
  /// In en, this message translates to:
  /// **'No coupons available right now.'**
  String get couponsEmpty;

  /// Coupon card saving (server value).
  ///
  /// In en, this message translates to:
  /// **'Save {amount} on this order'**
  String couponSavesOnCart(String amount);

  /// Coupon not eligible: below its minimum (server shortfall).
  ///
  /// In en, this message translates to:
  /// **'Add {amount} more to use this coupon'**
  String couponAddMore(String amount);

  /// Coupon not eligible: below its minimum, no shortfall sent.
  ///
  /// In en, this message translates to:
  /// **'Your cart is below this coupon\'s minimum order'**
  String get couponBelowMinimum;

  /// Coupon not eligible: other reason.
  ///
  /// In en, this message translates to:
  /// **'Not applicable on this cart'**
  String get couponNotApplicable;

  /// Snackbar after a coupon is applied.
  ///
  /// In en, this message translates to:
  /// **'{code} applied. You save {amount}.'**
  String couponAppliedMessage(String code, String amount);

  /// Validation: empty coupon code.
  ///
  /// In en, this message translates to:
  /// **'Enter a coupon code'**
  String get couponCodeRequired;

  /// Rider tip section title.
  ///
  /// In en, this message translates to:
  /// **'Tip your delivery partner'**
  String get tipTitle;

  /// Rider tip section text.
  ///
  /// In en, this message translates to:
  /// **'Say thanks with a tip. It goes to your delivery partner.'**
  String get tipBody;

  /// Custom tip chip.
  ///
  /// In en, this message translates to:
  /// **'Custom'**
  String get tipCustom;

  /// Custom tip dialog title.
  ///
  /// In en, this message translates to:
  /// **'Enter a tip'**
  String get tipCustomTitle;

  /// Custom tip field label.
  ///
  /// In en, this message translates to:
  /// **'Tip in ₹'**
  String get tipCustomLabel;

  /// Custom tip validation.
  ///
  /// In en, this message translates to:
  /// **'Enter a whole amount from ₹1 to ₹{max}'**
  String tipCustomInvalid(int max);

  /// Screen-reader label of a tip chip.
  ///
  /// In en, this message translates to:
  /// **'Tip {amount}'**
  String tipChipSemantics(String amount);

  /// Delivery instructions section title.
  ///
  /// In en, this message translates to:
  /// **'Delivery instructions'**
  String get instructionsTitle;

  /// Delivery instruction chip.
  ///
  /// In en, this message translates to:
  /// **'Don\'t ring the bell'**
  String get instructionDontRingBell;

  /// Delivery instruction chip.
  ///
  /// In en, this message translates to:
  /// **'Leave at the door'**
  String get instructionLeaveAtDoor;

  /// Delivery instruction chip.
  ///
  /// In en, this message translates to:
  /// **'Avoid calling'**
  String get instructionAvoidCalling;

  /// Free-text delivery instruction label.
  ///
  /// In en, this message translates to:
  /// **'Note for the delivery partner'**
  String get instructionsNoteLabel;

  /// Snackbar after the note is saved.
  ///
  /// In en, this message translates to:
  /// **'Instructions saved'**
  String get instructionsSaved;

  /// Bill section title.
  ///
  /// In en, this message translates to:
  /// **'Bill details'**
  String get billTitle;

  /// Bill row: MRP total.
  ///
  /// In en, this message translates to:
  /// **'Item total (MRP)'**
  String get billItemTotal;

  /// Bill row.
  ///
  /// In en, this message translates to:
  /// **'Product discount'**
  String get billProductDiscount;

  /// Bill row without a code.
  ///
  /// In en, this message translates to:
  /// **'Coupon discount'**
  String get billCouponDiscount;

  /// Bill row with the applied coupon code.
  ///
  /// In en, this message translates to:
  /// **'Coupon ({code})'**
  String billCouponDiscountCode(String code);

  /// Bill row.
  ///
  /// In en, this message translates to:
  /// **'Delivery fee'**
  String get billDeliveryFee;

  /// Bill value when the delivery fee is zero.
  ///
  /// In en, this message translates to:
  /// **'FREE'**
  String get billFree;

  /// Bill row.
  ///
  /// In en, this message translates to:
  /// **'Small cart fee'**
  String get billSmallCartFee;

  /// Bill row.
  ///
  /// In en, this message translates to:
  /// **'Handling fee'**
  String get billHandlingFee;

  /// Bill row.
  ///
  /// In en, this message translates to:
  /// **'Delivery partner tip'**
  String get billTip;

  /// Bill grand total row and checkout bar label.
  ///
  /// In en, this message translates to:
  /// **'To pay'**
  String get billToPay;

  /// Total savings banner (server value).
  ///
  /// In en, this message translates to:
  /// **'You save {amount} on this order'**
  String billSavings(String amount);

  /// A discount shown as a deduction, e.g. −₹50 (display only).
  ///
  /// In en, this message translates to:
  /// **'−{amount}'**
  String minusAmount(String amount);

  /// Checkout disabled below the minimum (server values).
  ///
  /// In en, this message translates to:
  /// **'Minimum order is {amount}. Add {shortfall} more to check out.'**
  String minimumOrderShortfall(String amount, String shortfall);

  /// Checkout disabled below the minimum, no shortfall sent.
  ///
  /// In en, this message translates to:
  /// **'Minimum order is {amount}.'**
  String minimumOrderNotMet(String amount);

  /// Cart warning and checkout blocker MIN_UNITS_NOT_MET: the order has fewer units (any mix of products) than the store's min_order_units. count = units_to_min_order, label = order_unit_label (e.g. cartons). Example: Add 2 more cartons to place your order (minimum 5 cartons).
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{Add 1 more to place your order (minimum {minimum} {label})} other{Add {count} more {label} to place your order (minimum {minimum} {label})}}'**
  String minimumUnitsShortfall(int count, int minimum, String label);

  /// Checkout blocker MIN_UNITS_NOT_MET when the server sends no units_to_min_order.
  ///
  /// In en, this message translates to:
  /// **'Minimum order is {minimum} {label}.'**
  String minimumUnitsNotMet(int minimum, String label);

  /// What an order unit is called when the server sends no order_unit_label (e.g. 'minimum 5 items').
  ///
  /// In en, this message translates to:
  /// **'items'**
  String get orderUnitsDefault;

  /// Cart line of an item with volume prices: the server's price_per_unit, e.g. ₹87/box.
  ///
  /// In en, this message translates to:
  /// **'{price}/carton'**
  String pricePerBox(String price);

  /// Small tag on a cart line billed at a volume tier (price_tier is set).
  ///
  /// In en, this message translates to:
  /// **'Wholesale rate'**
  String get wholesaleRateTag;

  /// Cart piggy card headline. count = units_to_next_tier, label = order unit label.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{Add 1 more} other{Add {count} more {label}}}'**
  String priceTierHeadline(int count, String label);

  /// Cart piggy card detail when one line gets cheaper.
  ///
  /// In en, this message translates to:
  /// **'and pay {price}/carton on {variant}'**
  String priceTierDetailLine(String price, String variant);

  /// Cart piggy card detail when several lines get cheaper.
  ///
  /// In en, this message translates to:
  /// **'and pay less per carton'**
  String get priceTierDetailMany;

  /// Cart piggy card button: opens search to add items.
  ///
  /// In en, this message translates to:
  /// **'Add more'**
  String get priceTierAddMore;

  /// Account tile and screen title for the Rewards screen (was My coupons, ADR 0002): free-carton rewards and coupons.
  ///
  /// In en, this message translates to:
  /// **'Rewards'**
  String get rewardsTitle;

  /// Label on a coupon made only for this customer.
  ///
  /// In en, this message translates to:
  /// **'For you'**
  String get couponForYou;

  /// Coupon minimum order value (server amount).
  ///
  /// In en, this message translates to:
  /// **'Min order {amount}'**
  String couponMinOrder(String amount);

  /// Snackbar after copying a coupon code.
  ///
  /// In en, this message translates to:
  /// **'Code {code} copied'**
  String couponCodeCopied(String code);

  /// Screen reader label of the copy-code chip.
  ///
  /// In en, this message translates to:
  /// **'Copy code {code}'**
  String couponCopySemantics(String code);

  /// My coupons: no store selected yet.
  ///
  /// In en, this message translates to:
  /// **'Choose your delivery location to see coupons'**
  String get couponsNeedLocation;

  /// My coupons: button to the location flow.
  ///
  /// In en, this message translates to:
  /// **'Choose location'**
  String get couponsChooseLocation;

  /// Rewards screen, Available tab: nothing to show.
  ///
  /// In en, this message translates to:
  /// **'No rewards or coupons right now'**
  String get rewardsEmpty;

  /// Cart nudge when one line gets cheaper at the next volume tier. count = next_price_tier.units_to_next_tier, label = order_unit_label (e.g. boxes), price = that line's next_tier_price, variant = its pack size (e.g. 1 L).
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{Add 1 more to get {price}/carton on {variant}} other{Add {count} more {label} to get {price}/carton on {variant}}}'**
  String priceTierNudgeLine(
    int count,
    String label,
    String price,
    String variant,
  );

  /// Cart nudge when several lines get cheaper at the next volume tier. count = next_price_tier.units_to_next_tier, label = order_unit_label.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{Add 1 more for lower prices} other{Add {count} more {label} for lower prices}}'**
  String priceTierNudge(int count, String label);

  /// Checkout disabled while the store is closed.
  ///
  /// In en, this message translates to:
  /// **'The store is closed right now. You can check out when it opens.'**
  String get cartStoreClosed;

  /// Cart screen primary action.
  ///
  /// In en, this message translates to:
  /// **'Proceed to checkout'**
  String get proceedToCheckout;

  /// After re-validation finds stock problems.
  ///
  /// In en, this message translates to:
  /// **'Some items in your cart changed. Please review them.'**
  String get cartReviewChanges;

  /// Checkout / payment method screen title.
  ///
  /// In en, this message translates to:
  /// **'Payment'**
  String get checkoutTitle;

  /// Payment method section title.
  ///
  /// In en, this message translates to:
  /// **'Pay with'**
  String get payWith;

  /// Payment method.
  ///
  /// In en, this message translates to:
  /// **'Pay online'**
  String get payOnline;

  /// Payment method subtitle.
  ///
  /// In en, this message translates to:
  /// **'UPI, cards, net banking and wallets'**
  String get payOnlineSubtitle;

  /// Payment method.
  ///
  /// In en, this message translates to:
  /// **'Cash on delivery'**
  String get payCod;

  /// Payment method subtitle.
  ///
  /// In en, this message translates to:
  /// **'Pay by cash or UPI when your order arrives'**
  String get payCodSubtitle;

  /// Shown under the disabled COD option when the server sends no reason.
  ///
  /// In en, this message translates to:
  /// **'Cash on delivery isn\'t available for this order'**
  String get codUnavailableFallback;

  /// Places a COD order.
  ///
  /// In en, this message translates to:
  /// **'Place order'**
  String get placeOrder;

  /// Places an online order and opens payment.
  ///
  /// In en, this message translates to:
  /// **'Pay {amount}'**
  String payAmount(String amount);

  /// Checkout progress.
  ///
  /// In en, this message translates to:
  /// **'Placing your order…'**
  String get checkoutPlacing;

  /// Checkout progress while the payment gateway is open.
  ///
  /// In en, this message translates to:
  /// **'Waiting for your payment…'**
  String get checkoutPaying;

  /// Checkout progress while the server verifies the payment.
  ///
  /// In en, this message translates to:
  /// **'Confirming your payment…'**
  String get checkoutVerifying;

  /// Order success title.
  ///
  /// In en, this message translates to:
  /// **'Order placed!'**
  String get orderPlacedTitle;

  /// Order number line.
  ///
  /// In en, this message translates to:
  /// **'Order {number}'**
  String orderNumber(String number);

  /// Order success payment line.
  ///
  /// In en, this message translates to:
  /// **'Paid {amount} online'**
  String paidOnlineAmount(String amount);

  /// Order success payment line for COD.
  ///
  /// In en, this message translates to:
  /// **'Pay {amount} on delivery'**
  String payOnDeliveryAmount(String amount);

  /// Opens order tracking.
  ///
  /// In en, this message translates to:
  /// **'Track order'**
  String get trackOrder;

  /// Goes back to Home.
  ///
  /// In en, this message translates to:
  /// **'Continue shopping'**
  String get continueShopping;

  /// Payment failed screen title.
  ///
  /// In en, this message translates to:
  /// **'Payment failed'**
  String get paymentFailedTitle;

  /// Payment failed screen text.
  ///
  /// In en, this message translates to:
  /// **'The payment for order {number} wasn\'t completed.'**
  String paymentNotCompleted(String number);

  /// Payment failed: the customer cancelled.
  ///
  /// In en, this message translates to:
  /// **'You closed the payment before it finished.'**
  String get paymentCancelled;

  /// Payment retry window end (IST).
  ///
  /// In en, this message translates to:
  /// **'Pay by {time} to keep this order.'**
  String paymentPayBy(String time);

  /// Retries an online payment.
  ///
  /// In en, this message translates to:
  /// **'Retry payment'**
  String get retryPayment;

  /// Cancels the unpaid order and returns to checkout.
  ///
  /// In en, this message translates to:
  /// **'Change payment method'**
  String get changePaymentMethod;

  /// Cancels an unpaid order.
  ///
  /// In en, this message translates to:
  /// **'Cancel order'**
  String get cancelOrder;

  /// Confirm dialog title.
  ///
  /// In en, this message translates to:
  /// **'Cancel this order?'**
  String get cancelOrderConfirm;

  /// Confirm dialog: don't cancel.
  ///
  /// In en, this message translates to:
  /// **'Keep order'**
  String get keepOrder;

  /// Snackbar/title after cancelling.
  ///
  /// In en, this message translates to:
  /// **'Order cancelled'**
  String get orderCancelled;

  /// Order became PAYMENT_FAILED (window expired, 08 T4).
  ///
  /// In en, this message translates to:
  /// **'The time to pay for order {number} has run out, so it wasn\'t placed. Your items are still in your cart.'**
  String paymentWindowOver(String number);

  /// Order is CANCELLED.
  ///
  /// In en, this message translates to:
  /// **'Order {number} was cancelled.'**
  String paymentOrderCancelled(String number);

  /// Goes to the cart.
  ///
  /// In en, this message translates to:
  /// **'Back to cart'**
  String get backToCart;

  /// Dev-only fake payment sheet title.
  ///
  /// In en, this message translates to:
  /// **'Test payment (dev build)'**
  String get fakePaymentTitle;

  /// Dev-only fake payment sheet text.
  ///
  /// In en, this message translates to:
  /// **'No real money moves. Choose how paying {amount} ends.'**
  String fakePaymentBody(String amount);

  /// Dev-only fake payment option.
  ///
  /// In en, this message translates to:
  /// **'Payment succeeds'**
  String get fakePaymentSucceed;

  /// Dev-only fake payment option.
  ///
  /// In en, this message translates to:
  /// **'Succeeds with a bad signature'**
  String get fakePaymentBadSignature;

  /// Dev-only fake payment option.
  ///
  /// In en, this message translates to:
  /// **'Payment fails'**
  String get fakePaymentFail;

  /// Dev-only fake payment option.
  ///
  /// In en, this message translates to:
  /// **'External wallet (result by webhook)'**
  String get fakePaymentWallet;

  /// Dev-only fake payment option.
  ///
  /// In en, this message translates to:
  /// **'Close checkout'**
  String get fakePaymentCancel;

  /// Checkout blocker NOT_SERVICEABLE.
  ///
  /// In en, this message translates to:
  /// **'We don\'t deliver to this address from this store. Choose another address.'**
  String get blockerNotServiceable;

  /// Checkout blocker MIN_QTY_REQUIRED.
  ///
  /// In en, this message translates to:
  /// **'Some items are below their minimum quantity. Fix them to continue.'**
  String get blockerMinQtyRequired;

  /// Checkout blocker COUPON_NOT_ELIGIBLE.
  ///
  /// In en, this message translates to:
  /// **'Your coupon no longer applies. Remove it or add items to continue.'**
  String get blockerCouponNotEligible;

  /// Checkout blocker COUPON_EXPIRED.
  ///
  /// In en, this message translates to:
  /// **'Your coupon has expired. Remove it to continue.'**
  String get blockerCouponExpired;

  /// Checkout blocker COUPON_INVALID.
  ///
  /// In en, this message translates to:
  /// **'Your coupon isn\'t valid any more. Remove it to continue.'**
  String get blockerCouponInvalid;

  /// Checkout blocker COUPON_USAGE_EXCEEDED.
  ///
  /// In en, this message translates to:
  /// **'You\'ve already used this coupon. Remove it to continue.'**
  String get blockerCouponUsed;

  /// Coupon not eligible: FIRST_ORDER_ONLY.
  ///
  /// In en, this message translates to:
  /// **'Only for your first order'**
  String get couponFirstOrderOnly;

  /// Coupon not eligible: NO_ELIGIBLE_ITEMS.
  ///
  /// In en, this message translates to:
  /// **'No items in your cart qualify for this coupon'**
  String get couponNoEligibleItems;

  /// Coupon not eligible: STORE.
  ///
  /// In en, this message translates to:
  /// **'Not valid at this store'**
  String get couponWrongStore;

  /// Coupon sheet: the coupon already on the cart.
  ///
  /// In en, this message translates to:
  /// **'Applied'**
  String get couponAppliedBadge;

  /// Coupon expiry date (IST).
  ///
  /// In en, this message translates to:
  /// **'Expires on {date}'**
  String couponExpiresOn(String date);

  /// PRICE_CHANGED with the server's old and new totals.
  ///
  /// In en, this message translates to:
  /// **'Your total changed from {before} to {after}. Please check the updated bill.'**
  String priceChangedDetail(String before, String after);

  /// STOCK_UNAVAILABLE for a line that can't be ordered at all.
  ///
  /// In en, this message translates to:
  /// **'{name} is now out of stock.'**
  String stockOutDetail(String name);

  /// STOCK_UNAVAILABLE with the server's orderable quantity.
  ///
  /// In en, this message translates to:
  /// **'Only {count} of {name} can be ordered now.'**
  String stockOnlyDetail(int count, String name);

  /// MIN_QTY_REQUIRED with the server's minimum, for a known cart line or tile.
  ///
  /// In en, this message translates to:
  /// **'You need to order at least {count} of {name}.'**
  String minQtyRequiredFor(int count, String name);

  /// Dialog when placing an order while another awaits payment.
  ///
  /// In en, this message translates to:
  /// **'An order is waiting for payment'**
  String get pendingOrderTitle;

  /// Dialog body (409 with pending_order_id).
  ///
  /// In en, this message translates to:
  /// **'Finish or cancel the payment for that order before placing a new one.'**
  String get pendingOrderBody;

  /// Opens the pending order's payment screen.
  ///
  /// In en, this message translates to:
  /// **'Go to that order'**
  String get pendingOrderAction;

  /// Home banner for a PAYMENT_PENDING order (recovery after the app was closed).
  ///
  /// In en, this message translates to:
  /// **'Order {number} is waiting for payment'**
  String pendingPaymentBanner(String number);

  /// Home banner action: opens the order's payment screen.
  ///
  /// In en, this message translates to:
  /// **'Pay now'**
  String get pendingPaymentAction;

  /// Order success ETA (IST).
  ///
  /// In en, this message translates to:
  /// **'Arriving by {time}'**
  String arrivingBy(String time);

  /// Payment screen when the server status read failed.
  ///
  /// In en, this message translates to:
  /// **'We couldn\'t check this order\'s payment status, so payment can\'t be retried yet.'**
  String get paymentStatusUnchecked;

  /// Re-reads the order's status from the server.
  ///
  /// In en, this message translates to:
  /// **'Check again'**
  String get checkAgain;

  /// Payment screen while the server status loads.
  ///
  /// In en, this message translates to:
  /// **'Checking the payment status…'**
  String get checkingPayment;

  /// Account row and screen title: the order list.
  ///
  /// In en, this message translates to:
  /// **'My orders'**
  String get myOrders;

  /// Order list section: orders not finished yet.
  ///
  /// In en, this message translates to:
  /// **'Active orders'**
  String get ordersActive;

  /// Order list section: finished orders.
  ///
  /// In en, this message translates to:
  /// **'Past orders'**
  String get ordersPast;

  /// Order list empty state.
  ///
  /// In en, this message translates to:
  /// **'You haven\'t placed an order yet. Your orders will show up here.'**
  String get ordersEmpty;

  /// Footer of a paged list when the next page failed.
  ///
  /// In en, this message translates to:
  /// **'Couldn\'t load more orders.'**
  String get ordersLoadMoreFailed;

  /// Units in an order.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{1 item} other{{count} items}}'**
  String orderItemCount(int count);

  /// Orders list: tile after the thumbnails for lines without a thumbnail (line_count - images, CA-29).
  ///
  /// In en, this message translates to:
  /// **'+{count}'**
  String orderMoreProductsTile(int count);

  /// Screen-reader label of the +N thumbnail tile (CA-29).
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{and 1 more product} other{and {count} more products}}'**
  String orderMoreProductsSemantics(int count);

  /// Order date (IST).
  ///
  /// In en, this message translates to:
  /// **'Placed on {date}'**
  String orderPlacedOn(String date);

  /// 08 §1 label: PAYMENT_PENDING.
  ///
  /// In en, this message translates to:
  /// **'Completing payment…'**
  String get orderStatusPaymentPending;

  /// 08 §1 label: PLACED.
  ///
  /// In en, this message translates to:
  /// **'Order placed'**
  String get orderStatusPlaced;

  /// 08 §1 label: ACCEPTED.
  ///
  /// In en, this message translates to:
  /// **'Order confirmed'**
  String get orderStatusAccepted;

  /// 08 §1 label: PACKING.
  ///
  /// In en, this message translates to:
  /// **'Packing your order'**
  String get orderStatusPacking;

  /// 08 §1 label: PACKED.
  ///
  /// In en, this message translates to:
  /// **'Packed, rider on the way to store'**
  String get orderStatusPacked;

  /// 08 §1 label: OUT_FOR_DELIVERY.
  ///
  /// In en, this message translates to:
  /// **'On the way'**
  String get orderStatusOutForDelivery;

  /// 08 §1 label: DELIVERED.
  ///
  /// In en, this message translates to:
  /// **'Delivered'**
  String get orderStatusDelivered;

  /// 08 §1 label: CANCELLED.
  ///
  /// In en, this message translates to:
  /// **'Cancelled'**
  String get orderStatusCancelled;

  /// 08 §1 label: PAYMENT_FAILED.
  ///
  /// In en, this message translates to:
  /// **'Payment failed'**
  String get orderStatusPaymentFailed;

  /// 08 §1 label: DELIVERY_FAILED and RETURNED.
  ///
  /// In en, this message translates to:
  /// **'Delivery unsuccessful'**
  String get orderStatusDeliveryFailed;

  /// A status this app version does not know.
  ///
  /// In en, this message translates to:
  /// **'Status unavailable'**
  String get orderStatusUnknown;

  /// Order detail title.
  ///
  /// In en, this message translates to:
  /// **'Order {number}'**
  String orderTitle(String number);

  /// Timeline step (03 §2.10).
  ///
  /// In en, this message translates to:
  /// **'Confirmed'**
  String get orderStageConfirmed;

  /// Timeline step (03 §2.10).
  ///
  /// In en, this message translates to:
  /// **'Packing'**
  String get orderStagePacking;

  /// Timeline step (03 §2.10).
  ///
  /// In en, this message translates to:
  /// **'On the way'**
  String get orderStageOnTheWay;

  /// Timeline step (03 §2.10).
  ///
  /// In en, this message translates to:
  /// **'Placed'**
  String get orderStagePlaced;

  /// Timeline step (03 §2.10).
  ///
  /// In en, this message translates to:
  /// **'Delivered'**
  String get orderStageDelivered;

  /// Order detail: the timeline header.
  ///
  /// In en, this message translates to:
  /// **'Order status'**
  String get orderTimelineTitle;

  /// Screen reader: a timeline step that was reached.
  ///
  /// In en, this message translates to:
  /// **'done'**
  String get orderStepDone;

  /// Screen reader: the current timeline step.
  ///
  /// In en, this message translates to:
  /// **'current'**
  String get orderStepCurrent;

  /// Screen reader: a timeline step not reached yet.
  ///
  /// In en, this message translates to:
  /// **'upcoming'**
  String get orderStepUpcoming;

  /// Order detail: the items header.
  ///
  /// In en, this message translates to:
  /// **'Items'**
  String get orderItemsTitle;

  /// Order line: quantity and unit price.
  ///
  /// In en, this message translates to:
  /// **'{quantity} × {price}'**
  String orderLineQuantity(int quantity, String price);

  /// Order detail: the payment header.
  ///
  /// In en, this message translates to:
  /// **'Payment'**
  String get orderPaymentTitle;

  /// Payment method: ONLINE.
  ///
  /// In en, this message translates to:
  /// **'Paid online'**
  String get paymentMethodOnline;

  /// Payment method: COD.
  ///
  /// In en, this message translates to:
  /// **'Cash on delivery'**
  String get paymentMethodCod;

  /// payment_status PENDING.
  ///
  /// In en, this message translates to:
  /// **'Payment not completed'**
  String get paymentStatusPending;

  /// payment_status PAID.
  ///
  /// In en, this message translates to:
  /// **'Paid'**
  String get paymentStatusPaid;

  /// payment_status FAILED.
  ///
  /// In en, this message translates to:
  /// **'Payment failed'**
  String get paymentStatusFailed;

  /// payment_status REFUND_PENDING.
  ///
  /// In en, this message translates to:
  /// **'Refund initiated'**
  String get paymentStatusRefundPending;

  /// payment_status REFUNDED.
  ///
  /// In en, this message translates to:
  /// **'Refunded'**
  String get paymentStatusRefunded;

  /// payment_status PARTIALLY_REFUNDED.
  ///
  /// In en, this message translates to:
  /// **'Partly refunded'**
  String get paymentStatusPartiallyRefunded;

  /// payment_status COD_PENDING.
  ///
  /// In en, this message translates to:
  /// **'Pay on delivery'**
  String get paymentStatusCodPending;

  /// payment_status COD_COLLECTED.
  ///
  /// In en, this message translates to:
  /// **'Paid on delivery'**
  String get paymentStatusCodCollected;

  /// A cancelled or failed order that was never paid.
  ///
  /// In en, this message translates to:
  /// **'No payment was taken for this order.'**
  String get noPaymentTaken;

  /// A cancelled cash-on-delivery order.
  ///
  /// In en, this message translates to:
  /// **'Nothing to pay for this order.'**
  String get nothingToPay;

  /// A pending refund (08 §6.4).
  ///
  /// In en, this message translates to:
  /// **'Refund of {amount} initiated. It reaches your original payment method in 5–7 working days.'**
  String refundInProgress(String amount);

  /// A processed refund.
  ///
  /// In en, this message translates to:
  /// **'{amount} refunded to your original payment method.'**
  String refundCompleted(String amount);

  /// A refund the gateway refused (ops retries it).
  ///
  /// In en, this message translates to:
  /// **'Your refund of {amount} is delayed. Our team is on it; contact support if you need help.'**
  String refundFailedNote(String amount);

  /// When a refund was processed (IST).
  ///
  /// In en, this message translates to:
  /// **'Refunded on {date}'**
  String refundedOn(String date);

  /// Order detail: the address header.
  ///
  /// In en, this message translates to:
  /// **'Delivery address'**
  String get orderDeliveryTo;

  /// Active order ETA (IST).
  ///
  /// In en, this message translates to:
  /// **'Arriving by {time}'**
  String orderArrivingBy(String time);

  /// Home active-order card (CA-10): the trailing label when it opens tracking.
  ///
  /// In en, this message translates to:
  /// **'Track'**
  String get activeOrderTrack;

  /// Home active-order card (CA-10): the trailing label when it opens the order detail.
  ///
  /// In en, this message translates to:
  /// **'Details'**
  String get activeOrderDetails;

  /// Home active-order card (CA-10) while out for delivery. Never shows the OTP itself.
  ///
  /// In en, this message translates to:
  /// **'Delivery OTP ready'**
  String get activeOrderOtpReady;

  /// Home active-order card (CA-10) for DELIVERY_FAILED.
  ///
  /// In en, this message translates to:
  /// **'We couldn\'t deliver it. See what happens next.'**
  String get activeOrderDeliveryFailedBody;

  /// Home (CA-10): under the card when there are more active orders.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{+1 more order in progress} other{+{count} more orders in progress}}'**
  String activeOrderMore(int count);

  /// Home (CA-10): opens My orders.
  ///
  /// In en, this message translates to:
  /// **'See all'**
  String get activeOrderSeeAll;

  /// Home active-order card (CA-10): its screen-reader label.
  ///
  /// In en, this message translates to:
  /// **'{summary}. Opens {destination}.'**
  String activeOrderSemantics(String summary, String destination);

  /// Destination in activeOrderSemantics.
  ///
  /// In en, this message translates to:
  /// **'tracking'**
  String get activeOrderOpensTracking;

  /// Destination in activeOrderSemantics.
  ///
  /// In en, this message translates to:
  /// **'the order details'**
  String get activeOrderOpensDetails;

  /// Order detail of a PAYMENT_PENDING order.
  ///
  /// In en, this message translates to:
  /// **'This order is waiting for payment.'**
  String get orderAwaitingPayment;

  /// Opens the payment screen of a PAYMENT_PENDING order.
  ///
  /// In en, this message translates to:
  /// **'Complete payment'**
  String get completePayment;

  /// Opens the GST invoice PDF.
  ///
  /// In en, this message translates to:
  /// **'Download invoice'**
  String get downloadInvoice;

  /// No app could open the invoice link.
  ///
  /// In en, this message translates to:
  /// **'Couldn\'t open the invoice. Install a PDF viewer or browser and try again.'**
  String get invoiceOpenFailed;

  /// Adds the order's items back to the cart.
  ///
  /// In en, this message translates to:
  /// **'Order again'**
  String get reorder;

  /// Reorder: everything was added.
  ///
  /// In en, this message translates to:
  /// **'Items added to your cart.'**
  String get reorderAllAdded;

  /// Reorder: nothing could be added.
  ///
  /// In en, this message translates to:
  /// **'None of these items can be ordered right now.'**
  String get reorderNothingAdded;

  /// Reorder dialog title when items are unavailable.
  ///
  /// In en, this message translates to:
  /// **'Some items were not added'**
  String get reorderSomeUnavailableTitle;

  /// Reorder: an out-of-stock item.
  ///
  /// In en, this message translates to:
  /// **'{name} is out of stock'**
  String reorderOutOfStock(String name);

  /// Reorder: a discontinued item.
  ///
  /// In en, this message translates to:
  /// **'{name} is no longer sold'**
  String reorderDiscontinued(String name);

  /// Reorder: the past order had fewer units than the item's minimum per order today (MIN_QTY_REQUIRED).
  ///
  /// In en, this message translates to:
  /// **'{name} wasn\'t added: it now has a higher minimum order quantity'**
  String reorderBelowMinimum(String name);

  /// Reorder: fewer units than ordered were available.
  ///
  /// In en, this message translates to:
  /// **'Only {count} of {name} added'**
  String reorderReduced(int count, String name);

  /// Order detail past the cancel window (08 §7).
  ///
  /// In en, this message translates to:
  /// **'Need to cancel?'**
  String get cannotCancelTitle;

  /// Order detail past the cancel window (08 §7).
  ///
  /// In en, this message translates to:
  /// **'Your order is already being packed, so it can no longer be cancelled in the app. Contact support for help.'**
  String get cannotCancelBody;

  /// Calls Jivo support.
  ///
  /// In en, this message translates to:
  /// **'Contact support'**
  String get contactSupport;

  /// Cancel sheet title.
  ///
  /// In en, this message translates to:
  /// **'Why are you cancelling?'**
  String get cancelSheetTitle;

  /// Cancel reason ORDERED_BY_MISTAKE.
  ///
  /// In en, this message translates to:
  /// **'Ordered by mistake'**
  String get cancelReasonOrderedByMistake;

  /// Cancel reason CHANGED_MIND.
  ///
  /// In en, this message translates to:
  /// **'Changed my mind'**
  String get cancelReasonChangedMind;

  /// Cancel reason DELIVERY_TOO_SLOW.
  ///
  /// In en, this message translates to:
  /// **'Delivery is taking too long'**
  String get cancelReasonDeliveryTooSlow;

  /// Cancel reason CHANGE_PAYMENT_METHOD.
  ///
  /// In en, this message translates to:
  /// **'Want to change the payment method'**
  String get cancelReasonChangePaymentMethod;

  /// Cancel reason PAYMENT_PROBLEM.
  ///
  /// In en, this message translates to:
  /// **'Problem with the payment'**
  String get cancelReasonPaymentProblem;

  /// Cancel reason OTHER.
  ///
  /// In en, this message translates to:
  /// **'Other'**
  String get cancelReasonOther;

  /// Cancel sheet refund info, paid online (08 §6.4).
  ///
  /// In en, this message translates to:
  /// **'You will get a full refund of {amount} to your original payment method in 5–7 working days.'**
  String cancelRefundOnline(String amount);

  /// Cancel sheet refund info, COD (08 §6.4).
  ///
  /// In en, this message translates to:
  /// **'Nothing is due for a cash-on-delivery order.'**
  String get cancelRefundCod;

  /// Cancel sheet info, order awaiting payment.
  ///
  /// In en, this message translates to:
  /// **'No payment was taken for this order, so there is nothing to refund.'**
  String get cancelRefundUnpaid;

  /// Cancel sheet confirm button.
  ///
  /// In en, this message translates to:
  /// **'Cancel order'**
  String get cancelConfirmAction;

  /// Cancel sheet hint before a reason is chosen.
  ///
  /// In en, this message translates to:
  /// **'Choose a reason to continue.'**
  String get cancelChooseReason;

  /// The store the order comes from.
  ///
  /// In en, this message translates to:
  /// **'From {store}'**
  String orderStoreName(String store);

  /// The coupon used on the order.
  ///
  /// In en, this message translates to:
  /// **'Coupon {code}'**
  String couponUsed(String code);

  /// Tracking ETA countdown.
  ///
  /// In en, this message translates to:
  /// **'{minutes, plural, =1{Arriving in 1 min} other{Arriving in {minutes} mins}}'**
  String trackingEtaMinutes(int minutes);

  /// Tracking: the ETA has passed.
  ///
  /// In en, this message translates to:
  /// **'Arriving any moment'**
  String get trackingArrivingNow;

  /// Tracking: data is arriving live.
  ///
  /// In en, this message translates to:
  /// **'Live'**
  String get trackingLive;

  /// Tracking: when the data was last received.
  ///
  /// In en, this message translates to:
  /// **'Updated {time}'**
  String trackingUpdatedAt(String time);

  /// Tracking: the last refresh failed.
  ///
  /// In en, this message translates to:
  /// **'Can’t update right now. Last update {time}. Pull down to try again.'**
  String trackingStale(String time);

  /// Tracking: well past the ETA, out for delivery.
  ///
  /// In en, this message translates to:
  /// **'Running a little late. Your rider is on the way.'**
  String get trackingLateOnTheWay;

  /// Tracking: well past the ETA, before pickup.
  ///
  /// In en, this message translates to:
  /// **'Taking a little longer than planned. Your order is being prepared.'**
  String get trackingLatePreparing;

  /// Tracking: opens support.
  ///
  /// In en, this message translates to:
  /// **'Get help'**
  String get trackingGetHelp;

  /// Tracking: OTP title when the rider is at the door.
  ///
  /// In en, this message translates to:
  /// **'Your rider is at the door. Delivery OTP'**
  String get trackingOtpAtDoorTitle;

  /// Tracking: rider row subtitle.
  ///
  /// In en, this message translates to:
  /// **'Location updated {when}'**
  String trackingRiderUpdated(String when);

  /// Tracking: under a minute ago.
  ///
  /// In en, this message translates to:
  /// **'just now'**
  String get trackingJustNow;

  /// Tracking: minutes ago.
  ///
  /// In en, this message translates to:
  /// **'{n, plural, =1{1 min ago} other{{n} min ago}}'**
  String trackingMinutesAgo(int n);

  /// Tracking: an IST time.
  ///
  /// In en, this message translates to:
  /// **'at {time}'**
  String trackingAtTime(String time);

  /// Tracking: delivered time.
  ///
  /// In en, this message translates to:
  /// **'Delivered at {time}'**
  String trackingDeliveredAt(String time);

  /// Tracking: cancelled order.
  ///
  /// In en, this message translates to:
  /// **'This order was cancelled. See the order details for any refund.'**
  String get trackingCancelledBody;

  /// Tracking: rate button.
  ///
  /// In en, this message translates to:
  /// **'Rate your order'**
  String get trackingRateOrder;

  /// Tracking before a rider is assigned.
  ///
  /// In en, this message translates to:
  /// **'Assigning a delivery partner…'**
  String get trackingRiderAssigning;

  /// Tracking: the rider card.
  ///
  /// In en, this message translates to:
  /// **'Your delivery partner'**
  String get trackingRiderLabel;

  /// Tracking: call the rider.
  ///
  /// In en, this message translates to:
  /// **'Call {name}'**
  String trackingCallRider(String name);

  /// Tracking: the delivery OTP.
  ///
  /// In en, this message translates to:
  /// **'Delivery OTP'**
  String get trackingOtpTitle;

  /// Tracking: OTP guidance.
  ///
  /// In en, this message translates to:
  /// **'Share this with your rider at the door, only when you receive your order.'**
  String get trackingOtpHint;

  /// Route sketch: the store end.
  ///
  /// In en, this message translates to:
  /// **'Store'**
  String get trackingMapStore;

  /// Route sketch: the customer end.
  ///
  /// In en, this message translates to:
  /// **'You'**
  String get trackingMapHome;

  /// Route sketch for screen readers.
  ///
  /// In en, this message translates to:
  /// **'The rider is {percent} percent of the way to you.'**
  String trackingMapSemantics(int percent);

  /// Tracking: opens the order detail.
  ///
  /// In en, this message translates to:
  /// **'Order details'**
  String get trackingViewDetails;

  /// Inbox title and account row.
  ///
  /// In en, this message translates to:
  /// **'Notifications'**
  String get notificationsTitle;

  /// Inbox empty state.
  ///
  /// In en, this message translates to:
  /// **'No notifications yet. Order updates and offers will show up here.'**
  String get notificationsEmpty;

  /// Screen reader: an unread notification.
  ///
  /// In en, this message translates to:
  /// **'Unread'**
  String get notificationUnread;

  /// Inbox app-bar action.
  ///
  /// In en, this message translates to:
  /// **'Mark all as read'**
  String get notificationsMarkAllRead;

  /// Screen reader: the unread badge on the account row.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{1 unread notification} other{{count} unread notifications}}'**
  String notificationsUnreadCount(int count);

  /// Inbox footer when the next page fails.
  ///
  /// In en, this message translates to:
  /// **'Couldn\'t load more notifications.'**
  String get notificationsLoadMoreFailed;

  /// Order line: units the store marked unavailable (08 T8a).
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{1 unit was unavailable and is not charged} other{{count} units were unavailable and are not charged}}'**
  String orderLineUnavailable(int count);

  /// Order detail: the cancellation section header.
  ///
  /// In en, this message translates to:
  /// **'Why this order was cancelled'**
  String get orderCancelledTitle;

  /// Screen reader: the delivery OTP read digit by digit.
  ///
  /// In en, this message translates to:
  /// **'Delivery OTP {digits}'**
  String trackingOtpSemantics(String digits);

  /// Rate order screen title.
  ///
  /// In en, this message translates to:
  /// **'Rate your order'**
  String get rateOrderTitle;

  /// Rate order: the order stars question.
  ///
  /// In en, this message translates to:
  /// **'How was your order?'**
  String get rateOrderQuestion;

  /// Rate order: tags for 4-5 stars.
  ///
  /// In en, this message translates to:
  /// **'What went well?'**
  String get rateTagsPositive;

  /// Rate order: tags for 1-3 stars.
  ///
  /// In en, this message translates to:
  /// **'What went wrong?'**
  String get rateTagsNegative;

  /// Rate order: the rider stars.
  ///
  /// In en, this message translates to:
  /// **'Rate your delivery partner'**
  String get rateRiderQuestion;

  /// Rate order: the rider rating can be skipped.
  ///
  /// In en, this message translates to:
  /// **'Optional'**
  String get rateRiderOptional;

  /// Rate order: the comment field.
  ///
  /// In en, this message translates to:
  /// **'Tell us more'**
  String get rateCommentLabel;

  /// Rate order: comment hint.
  ///
  /// In en, this message translates to:
  /// **'Anything we should know? (optional)'**
  String get rateCommentHint;

  /// Rate order: shown until stars are picked.
  ///
  /// In en, this message translates to:
  /// **'Pick a star rating to submit.'**
  String get rateChooseStars;

  /// Rate order: submit button.
  ///
  /// In en, this message translates to:
  /// **'Submit'**
  String get rateSubmit;

  /// A star in the rating picker.
  ///
  /// In en, this message translates to:
  /// **'{stars, plural, =1{1 star} other{{stars} stars}}'**
  String rateStars(int stars);

  /// Rating tag.
  ///
  /// In en, this message translates to:
  /// **'On time'**
  String get rateTagOnTime;

  /// Rating tag.
  ///
  /// In en, this message translates to:
  /// **'Well packed'**
  String get rateTagWellPacked;

  /// Rating tag.
  ///
  /// In en, this message translates to:
  /// **'Fresh products'**
  String get rateTagFresh;

  /// Rating tag.
  ///
  /// In en, this message translates to:
  /// **'Polite delivery partner'**
  String get rateTagPoliteRider;

  /// Rating tag.
  ///
  /// In en, this message translates to:
  /// **'Late delivery'**
  String get rateTagLate;

  /// Rating tag.
  ///
  /// In en, this message translates to:
  /// **'Damaged items'**
  String get rateTagDamaged;

  /// Rating tag.
  ///
  /// In en, this message translates to:
  /// **'Missing items'**
  String get rateTagMissing;

  /// Rating tag.
  ///
  /// In en, this message translates to:
  /// **'Rude delivery partner'**
  String get rateTagRudeRider;

  /// Snackbar after rating.
  ///
  /// In en, this message translates to:
  /// **'Thanks for your feedback!'**
  String get ratingThanks;

  /// Order detail: the customer's rating.
  ///
  /// In en, this message translates to:
  /// **'{stars, plural, =1{You rated this order 1 star} other{You rated this order {stars} stars}}'**
  String ratedOrder(int stars);

  /// Rated order: the customer's rider rating.
  ///
  /// In en, this message translates to:
  /// **'{stars, plural, =1{You rated the delivery partner 1 star} other{You rated the delivery partner {stars} stars}}'**
  String ratedRider(int stars);

  /// Help screen title and account row.
  ///
  /// In en, this message translates to:
  /// **'Help & support'**
  String get helpTitle;

  /// Help: start a ticket.
  ///
  /// In en, this message translates to:
  /// **'Get help with an order'**
  String get helpWithOrder;

  /// Help: start a ticket subtitle.
  ///
  /// In en, this message translates to:
  /// **'Missing, damaged or wrong items, refunds and more'**
  String get helpWithOrderSubtitle;

  /// Order detail: open a ticket for this order.
  ///
  /// In en, this message translates to:
  /// **'Get help with this order'**
  String get helpWithThisOrder;

  /// Help: the customer's tickets.
  ///
  /// In en, this message translates to:
  /// **'My tickets'**
  String get myTickets;

  /// Help: call the support phone.
  ///
  /// In en, this message translates to:
  /// **'Call support'**
  String get callSupport;

  /// Help: email customer care; the address shows under it.
  ///
  /// In en, this message translates to:
  /// **'Email us'**
  String get emailSupport;

  /// Help: FAQ section.
  ///
  /// In en, this message translates to:
  /// **'Frequently asked questions'**
  String get faqTitle;

  /// Help: no FAQs.
  ///
  /// In en, this message translates to:
  /// **'No FAQs yet.'**
  String get faqEmpty;

  /// New ticket screen title and button.
  ///
  /// In en, this message translates to:
  /// **'New ticket'**
  String get newTicket;

  /// Tickets empty state.
  ///
  /// In en, this message translates to:
  /// **'You have no support tickets.'**
  String get ticketsEmpty;

  /// Snackbar after a ticket is created.
  ///
  /// In en, this message translates to:
  /// **'Ticket created. We\'ll reply here soon.'**
  String get ticketCreated;

  /// New ticket: the related order.
  ///
  /// In en, this message translates to:
  /// **'Order'**
  String get ticketOrderLabel;

  /// New ticket: pick an order.
  ///
  /// In en, this message translates to:
  /// **'Choose an order (optional)'**
  String get ticketChooseOrder;

  /// New ticket: unlink the order.
  ///
  /// In en, this message translates to:
  /// **'Remove order'**
  String get ticketRemoveOrder;

  /// New ticket: the issue type.
  ///
  /// In en, this message translates to:
  /// **'What\'s the issue?'**
  String get ticketIssueLabel;

  /// New ticket: no issue type picked.
  ///
  /// In en, this message translates to:
  /// **'Choose an issue type.'**
  String get ticketChooseIssue;

  /// New ticket: the message field.
  ///
  /// In en, this message translates to:
  /// **'Describe the issue'**
  String get ticketMessageLabel;

  /// New ticket: message hint.
  ///
  /// In en, this message translates to:
  /// **'Tell us what happened'**
  String get ticketMessageHint;

  /// New ticket: message too short.
  ///
  /// In en, this message translates to:
  /// **'Please write at least {min} characters.'**
  String ticketMessageTooShort(int min);

  /// New ticket: submit.
  ///
  /// In en, this message translates to:
  /// **'Create ticket'**
  String get ticketSubmit;

  /// Ticket detail: closed ticket.
  ///
  /// In en, this message translates to:
  /// **'This ticket is closed. Create a new ticket if you still need help.'**
  String get ticketClosedNote;

  /// Ticket thread: the customer's message.
  ///
  /// In en, this message translates to:
  /// **'You'**
  String get ticketYou;

  /// Ticket thread: a support message.
  ///
  /// In en, this message translates to:
  /// **'Jivo support'**
  String get ticketSupport;

  /// Ticket thread: reply field.
  ///
  /// In en, this message translates to:
  /// **'Write a reply'**
  String get ticketReplyHint;

  /// Ticket thread: send button.
  ///
  /// In en, this message translates to:
  /// **'Send'**
  String get ticketSend;

  /// Ticket: add a photo to the message.
  ///
  /// In en, this message translates to:
  /// **'Add photo'**
  String get ticketAddPhoto;

  /// New ticket: the photos section.
  ///
  /// In en, this message translates to:
  /// **'Photos (optional, up to {max})'**
  String ticketPhotosHint(int max);

  /// Ticket photo source: camera.
  ///
  /// In en, this message translates to:
  /// **'Take a photo'**
  String get ticketPhotoCamera;

  /// Ticket photo source: gallery.
  ///
  /// In en, this message translates to:
  /// **'Choose from gallery'**
  String get ticketPhotoGallery;

  /// Ticket: remove a picked photo.
  ///
  /// In en, this message translates to:
  /// **'Remove photo {number}'**
  String ticketPhotoRemove(int number);

  /// Ticket thread: a message photo (semantic label).
  ///
  /// In en, this message translates to:
  /// **'Photo {number}'**
  String ticketPhotoOpen(int number);

  /// Ticket thread: a photo that failed to load (signed links expire).
  ///
  /// In en, this message translates to:
  /// **'Photo unavailable. Pull down to refresh.'**
  String get ticketPhotoUnavailable;

  /// Ticket photo: wrong type.
  ///
  /// In en, this message translates to:
  /// **'This file type isn\'t supported. Choose a JPEG, PNG or WebP photo.'**
  String get ticketPhotoUnsupported;

  /// Ticket photo: over the API limit.
  ///
  /// In en, this message translates to:
  /// **'This photo is larger than {mb} MB. Choose a smaller one.'**
  String ticketPhotoTooLarge(int mb);

  /// Ticket photo: too many photos.
  ///
  /// In en, this message translates to:
  /// **'You can add up to {max} photos to a message.'**
  String ticketPhotoTooMany(int max);

  /// Ticket photo: the server refused the size (HTTP 413).
  ///
  /// In en, this message translates to:
  /// **'This photo is too large to upload. Try a smaller photo or a screenshot of it.'**
  String get ticketPhotoRejectedSize;

  /// Ticket photo: the picker failed.
  ///
  /// In en, this message translates to:
  /// **'Couldn\'t open the camera or gallery. Check the app\'s permissions and try again.'**
  String get ticketPhotoPickFailed;

  /// New ticket: the text of the message that carries the photos.
  ///
  /// In en, this message translates to:
  /// **'Photos of the issue'**
  String get ticketPhotosMessage;

  /// New ticket: created, photo upload failed.
  ///
  /// In en, this message translates to:
  /// **'Ticket created, but the photos weren\'t added. {reason} You can add them from the ticket.'**
  String ticketPhotosNotAdded(String reason);

  /// Ticket issue type.
  ///
  /// In en, this message translates to:
  /// **'Missing items'**
  String get ticketMissingItems;

  /// Ticket issue type.
  ///
  /// In en, this message translates to:
  /// **'Damaged items'**
  String get ticketDamagedItems;

  /// Ticket issue type.
  ///
  /// In en, this message translates to:
  /// **'Wrong items'**
  String get ticketWrongItems;

  /// Ticket issue type.
  ///
  /// In en, this message translates to:
  /// **'Late delivery'**
  String get ticketLateDelivery;

  /// Ticket issue type.
  ///
  /// In en, this message translates to:
  /// **'Payment or refund'**
  String get ticketPaymentRefund;

  /// Ticket issue type.
  ///
  /// In en, this message translates to:
  /// **'My account'**
  String get ticketAccount;

  /// Ticket issue type.
  ///
  /// In en, this message translates to:
  /// **'Something else'**
  String get ticketOther;

  /// Ticket status.
  ///
  /// In en, this message translates to:
  /// **'Open'**
  String get ticketStatusOpen;

  /// Ticket status.
  ///
  /// In en, this message translates to:
  /// **'In progress'**
  String get ticketStatusInProgress;

  /// Ticket status.
  ///
  /// In en, this message translates to:
  /// **'Resolved'**
  String get ticketStatusResolved;

  /// Ticket status.
  ///
  /// In en, this message translates to:
  /// **'Closed'**
  String get ticketStatusClosed;

  /// Account: the About page.
  ///
  /// In en, this message translates to:
  /// **'About Jivo'**
  String get aboutJivo;

  /// CMS page without content.
  ///
  /// In en, this message translates to:
  /// **'This page has no content yet.'**
  String get cmsPageEmpty;

  /// CMS page: last update date.
  ///
  /// In en, this message translates to:
  /// **'Last updated {date}'**
  String cmsUpdatedOn(String date);

  /// CMS page missing on the server (404): fall back to the policy URL.
  ///
  /// In en, this message translates to:
  /// **'This page isn\'t available in the app right now. You can read it in your browser.'**
  String get cmsPageUnavailable;

  /// Button: open a page in the browser.
  ///
  /// In en, this message translates to:
  /// **'Open in browser'**
  String get openInBrowser;

  /// Checkout: the payment gateway is down when placing an ONLINE order (503 SERVICE_UNAVAILABLE, M6).
  ///
  /// In en, this message translates to:
  /// **'Payment service is unavailable right now. Try again, or choose Cash on Delivery.'**
  String get onlinePaymentUnavailable;

  /// Tracking/order detail: task PICKED_UP (order OUT_FOR_DELIVERY).
  ///
  /// In en, this message translates to:
  /// **'Order picked up'**
  String get deliveryStagePickedUpTitle;

  /// Tracking/order detail: picked-up explanation.
  ///
  /// In en, this message translates to:
  /// **'Your rider has your order and is on the way.'**
  String get deliveryStagePickedUpBody;

  /// Tracking/order detail: task AT_CUSTOMER.
  ///
  /// In en, this message translates to:
  /// **'Rider is arriving'**
  String get deliveryStageArrivingTitle;

  /// Tracking/order detail: arriving explanation.
  ///
  /// In en, this message translates to:
  /// **'Your rider has reached your location. Keep your delivery OTP ready.'**
  String get deliveryStageArrivingBody;

  /// Tracking/order detail: order DELIVERY_FAILED.
  ///
  /// In en, this message translates to:
  /// **'Delivery failed'**
  String get deliveryStageFailedTitle;

  /// Tracking/order detail: delivery-failed explanation.
  ///
  /// In en, this message translates to:
  /// **'We couldn\'t deliver your order. The items are going back to the store.'**
  String get deliveryStageFailedBody;

  /// Tracking/order detail: order RETURNED.
  ///
  /// In en, this message translates to:
  /// **'Order returned'**
  String get deliveryStageReturnedTitle;

  /// Tracking/order detail: returned explanation.
  ///
  /// In en, this message translates to:
  /// **'Your items are back at the store.'**
  String get deliveryStageReturnedBody;

  /// Failed/returned delivery: payment_status REFUND_PENDING.
  ///
  /// In en, this message translates to:
  /// **'Your refund has started. It goes back to your original payment method.'**
  String get refundNoteStarted;

  /// Failed/returned delivery: payment_status REFUNDED or PARTIALLY_REFUNDED; amount is the server's amount_refunded.
  ///
  /// In en, this message translates to:
  /// **'{amount} refunded to your original payment method.'**
  String refundNoteDone(String amount);

  /// Cash on delivery: the server's bill grand total to hand to the rider.
  ///
  /// In en, this message translates to:
  /// **'Pay {amount} to the rider'**
  String codPayRiderTitle(String amount);

  /// Cash on delivery: how to pay.
  ///
  /// In en, this message translates to:
  /// **'Cash on delivery. Pay by cash or UPI when your order arrives.'**
  String get codPayRiderHint;

  /// Screen-reader label/tooltip of the menu on a saved address (CA-08).
  ///
  /// In en, this message translates to:
  /// **'More options for {label}'**
  String addressMoreOptions(String label);

  /// Word next to the veg mark on product detail (CA-12).
  ///
  /// In en, this message translates to:
  /// **'Veg'**
  String get vegShort;

  /// Word next to the non-veg mark on product detail (CA-12).
  ///
  /// In en, this message translates to:
  /// **'Non-veg'**
  String get nonVegShort;

  /// Under the cart total while a cart change is in flight (CA-20).
  ///
  /// In en, this message translates to:
  /// **'Updating…'**
  String get cartUpdating;

  /// Checkout notice title after PRICE_CHANGED (CA-19).
  ///
  /// In en, this message translates to:
  /// **'Your total changed'**
  String get priceChangedNoticeTitle;

  /// Checkout notice after PRICE_CHANGED; amounts are the server's old and new totals (CA-19).
  ///
  /// In en, this message translates to:
  /// **'from {before} to {after}. Check the bill below, then pay.'**
  String priceChangedNoticeBody(String before, String after);

  /// Snackbar after removing a cart line; name is product and pack size (CA-18).
  ///
  /// In en, this message translates to:
  /// **'Removed {name}'**
  String removedFromCart(String name);

  /// Snackbar action that restores a removed cart line (CA-18).
  ///
  /// In en, this message translates to:
  /// **'Undo'**
  String get undo;

  /// Order detail notice: units the store marked unavailable (08 T8a, CA-27).
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{1 item couldn\'t be supplied} other{{count} items couldn\'t be supplied}}'**
  String unsuppliedTitle(int count);

  /// Order detail notice: one line, unavailable units out of the ordered quantity (CA-27).
  ///
  /// In en, this message translates to:
  /// **'{name}: {missing} of {ordered}'**
  String unsuppliedLine(String name, int missing, int ordered);

  /// Order detail notice: further lines not listed (CA-27).
  ///
  /// In en, this message translates to:
  /// **'and {count} more'**
  String unsuppliedMore(int count);

  /// Order detail notice: the server's ITEMS_UNAVAILABLE refund, still pending (CA-27).
  ///
  /// In en, this message translates to:
  /// **'{amount} is being refunded to your original payment method.'**
  String unsuppliedRefundPending(String amount);

  /// Refund line: a processed ITEMS_UNAVAILABLE refund (CA-27).
  ///
  /// In en, this message translates to:
  /// **'{amount} refunded for items the store couldn\'t supply.'**
  String refundUnsuppliedCompleted(String amount);

  /// Refund line: a pending ITEMS_UNAVAILABLE refund (CA-27).
  ///
  /// In en, this message translates to:
  /// **'Refund of {amount} for items the store couldn\'t supply has started. It reaches your original payment method in 5–7 working days.'**
  String refundUnsuppliedInProgress(String amount);

  /// Pill on a ticket thread: support replied while the customer was scrolled up; tap scrolls down (CA-30).
  ///
  /// In en, this message translates to:
  /// **'New reply'**
  String get ticketNewReply;

  /// Screen-reader label of the reply counter (CA-30).
  ///
  /// In en, this message translates to:
  /// **'{used} of {max} characters used'**
  String charactersUsed(int used, int max);

  /// Screen-reader label of read-only stars (CA-34).
  ///
  /// In en, this message translates to:
  /// **'Rated {stars} out of 5'**
  String ratedOutOfFive(int stars);

  /// Under Detect my location while GPS runs (CA-09).
  ///
  /// In en, this message translates to:
  /// **'Finding your location… This can take a few seconds.'**
  String get detectingLocation;

  /// Screen-reader label of a home banner with its position (CA-16).
  ///
  /// In en, this message translates to:
  /// **'Offer: {title}, banner {index} of {count}'**
  String bannerSemanticsOf(String title, int index, int count);

  /// Android notification channel name (system settings) for order status, delivery and support replies.
  ///
  /// In en, this message translates to:
  /// **'Order updates'**
  String get pushChannelOrdersName;

  /// Android notification channel description for the orders channel.
  ///
  /// In en, this message translates to:
  /// **'Order status, delivery and support replies'**
  String get pushChannelOrdersDescription;

  /// Android notification channel name for promotions and other messages.
  ///
  /// In en, this message translates to:
  /// **'Offers and news'**
  String get pushChannelGeneralName;

  /// Android notification channel description for the general channel.
  ///
  /// In en, this message translates to:
  /// **'Offers, new products and other messages from Jivo'**
  String get pushChannelGeneralDescription;

  /// Tracking freshness: when data last arrived (relative).
  ///
  /// In en, this message translates to:
  /// **'Updated {ago}'**
  String trackingUpdatedAgo(String ago);

  /// Tracking freshness, after Live: when the rider's position last changed.
  ///
  /// In en, this message translates to:
  /// **'Updated {ago}'**
  String trackingLiveUpdatedAgo(String ago);

  /// Tracking: seconds ago.
  ///
  /// In en, this message translates to:
  /// **'{n, plural, =1{1 sec ago} other{{n} sec ago}}'**
  String trackingSecondsAgo(int n);

  /// Tracking: the rider's position is old; never shown as live.
  ///
  /// In en, this message translates to:
  /// **'Rider\'s location last updated {ago}'**
  String trackingRiderStale(String ago);

  /// Tracking: a rider is assigned but no position yet.
  ///
  /// In en, this message translates to:
  /// **'Waiting for the rider\'s location'**
  String get trackingRiderNoFix;

  /// Tracking: refresh failed; relative time.
  ///
  /// In en, this message translates to:
  /// **'Can’t update right now. Last update {ago}. Pull down to try again.'**
  String trackingStaleAgo(String ago);

  /// Tracking: road distance left (server value), kilometres with one decimal.
  ///
  /// In en, this message translates to:
  /// **'{km} km away'**
  String trackingDistanceKm(String km);

  /// Tracking: road distance left (server value) under 1 km.
  ///
  /// In en, this message translates to:
  /// **'{m} m away'**
  String trackingDistanceM(int m);

  /// Rider vehicle.
  ///
  /// In en, this message translates to:
  /// **'Bicycle'**
  String get trackingVehicleBicycle;

  /// Rider vehicle.
  ///
  /// In en, this message translates to:
  /// **'E-bike'**
  String get trackingVehicleEBike;

  /// Rider vehicle.
  ///
  /// In en, this message translates to:
  /// **'Motorbike'**
  String get trackingVehicleMotorbike;

  /// Rider vehicle.
  ///
  /// In en, this message translates to:
  /// **'Scooter'**
  String get trackingVehicleScooter;

  /// Tracking: title over the 8-step timeline.
  ///
  /// In en, this message translates to:
  /// **'Order progress'**
  String get trackingProgressTitle;

  /// Tracking step 1.
  ///
  /// In en, this message translates to:
  /// **'Order confirmed'**
  String get trackStepConfirmed;

  /// Tracking step 2.
  ///
  /// In en, this message translates to:
  /// **'Preparing your order'**
  String get trackStepPreparing;

  /// Tracking step 3.
  ///
  /// In en, this message translates to:
  /// **'Packed'**
  String get trackStepPacked;

  /// Tracking step 4.
  ///
  /// In en, this message translates to:
  /// **'Rider assigned'**
  String get trackStepRiderAssigned;

  /// Tracking step 5.
  ///
  /// In en, this message translates to:
  /// **'Picked up'**
  String get trackStepPickedUp;

  /// Tracking step 6.
  ///
  /// In en, this message translates to:
  /// **'On the way'**
  String get trackStepOnTheWay;

  /// Tracking step 7.
  ///
  /// In en, this message translates to:
  /// **'Arriving'**
  String get trackStepArriving;

  /// Tracking step 8.
  ///
  /// In en, this message translates to:
  /// **'Delivered'**
  String get trackStepDelivered;

  /// Screen reader: a finished tracking step.
  ///
  /// In en, this message translates to:
  /// **'{step}, done'**
  String trackStepDoneSemantics(String step);

  /// Screen reader: the step the order is at.
  ///
  /// In en, this message translates to:
  /// **'{step}, current step'**
  String trackStepCurrentSemantics(String step);

  /// Screen reader: a step still to come.
  ///
  /// In en, this message translates to:
  /// **'{step}, not yet'**
  String trackStepPendingSemantics(String step);

  /// Tracking map: button that fits the rider, store and you on screen.
  ///
  /// In en, this message translates to:
  /// **'Show the whole route'**
  String get trackingRecenter;

  /// Tracking map: chip when the rider's position is old or updates stopped.
  ///
  /// In en, this message translates to:
  /// **'Location not live'**
  String get trackingMapNotLive;

  /// Tracking sheet: opens support with the order attached.
  ///
  /// In en, this message translates to:
  /// **'Need help with this order?'**
  String get trackingHelp;

  /// Tracking: rider row subtitle with the vehicle type.
  ///
  /// In en, this message translates to:
  /// **'Your delivery partner · {vehicle}'**
  String trackingRiderWithVehicle(String vehicle);

  /// Rewards screen tab: rewards and coupons that can be used or are on an order.
  ///
  /// In en, this message translates to:
  /// **'Available'**
  String get rewardsTabAvailable;

  /// Rewards screen tab: earned, claimed, used, expired and volume-offer free cartons.
  ///
  /// In en, this message translates to:
  /// **'History'**
  String get rewardsTabHistory;

  /// Rewards screen, Available tab: heading above the free-carton rewards.
  ///
  /// In en, this message translates to:
  /// **'Free cartons'**
  String get rewardsSectionFreeCartons;

  /// Rewards screen, Available tab: heading above the coupons.
  ///
  /// In en, this message translates to:
  /// **'Coupons'**
  String get rewardsSectionCoupons;

  /// Rewards screen, History tab: empty state.
  ///
  /// In en, this message translates to:
  /// **'No rewards history yet'**
  String get rewardsHistoryEmpty;

  /// A number of free cartons (ADR 0002), e.g. on a reward card or in referral copy.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{1 free carton} other{{count} free cartons}}'**
  String freeCartonCount(int count);

  /// Where a free-carton reward came from: the gift for a new account.
  ///
  /// In en, this message translates to:
  /// **'Welcome gift'**
  String get rewardSourceWelcome;

  /// Where a free-carton reward came from: a referral (either side).
  ///
  /// In en, this message translates to:
  /// **'Referral reward'**
  String get rewardSourceReferral;

  /// Reward status chip: can be used now.
  ///
  /// In en, this message translates to:
  /// **'Available'**
  String get rewardStatusAvailable;

  /// Reward status chip: on an order that is placed but not delivered yet.
  ///
  /// In en, this message translates to:
  /// **'Claimed'**
  String get rewardStatusClaimed;

  /// Claimed reward: the order it is on. number = order_number, e.g. JV-261125-000123.
  ///
  /// In en, this message translates to:
  /// **'On your order {number}'**
  String rewardOnOrder(String number);

  /// Reward card button: pick a size and add the free carton to the cart.
  ///
  /// In en, this message translates to:
  /// **'Use'**
  String get rewardUse;

  /// Screen reader label of the Use button on a free-carton reward. count = the reward's quantity (ADR 0003).
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{Use your free carton} other{Use your {count} free cartons}}'**
  String rewardUseSemantics(int count);

  /// Reward card: this reward is applied to the current cart.
  ///
  /// In en, this message translates to:
  /// **'In your cart'**
  String get rewardInCart;

  /// Reward card button when the reward is already on the cart.
  ///
  /// In en, this message translates to:
  /// **'View cart'**
  String get rewardViewCart;

  /// Rewards history: a reward was given.
  ///
  /// In en, this message translates to:
  /// **'Earned'**
  String get rewardHistoryEarned;

  /// Rewards history: a reward was put on an order.
  ///
  /// In en, this message translates to:
  /// **'Claimed'**
  String get rewardHistoryClaimed;

  /// Rewards history: the order with the reward was delivered.
  ///
  /// In en, this message translates to:
  /// **'Used'**
  String get rewardHistoryUsed;

  /// Rewards history: a reward ran out unused.
  ///
  /// In en, this message translates to:
  /// **'Expired'**
  String get rewardHistoryExpired;

  /// Rewards history: free cartons from the buy-N-get-1-free offer on a delivered order.
  ///
  /// In en, this message translates to:
  /// **'Volume offer'**
  String get rewardHistoryVolumeFree;

  /// Rewards history row: the order number.
  ///
  /// In en, this message translates to:
  /// **'Order {number}'**
  String rewardHistoryOrder(String number);

  /// Size picker sheet title (Rewards > Use, or Apply on a free-carton reward), only when the store has no fixed free size. count = the reward's quantity.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{Pick a size for your free carton} other{Pick a size for your {count} free cartons}}'**
  String freeSizeTitle(int count);

  /// Size picker: the free carton does not count toward the store's minimum. minimum = min_order_units, label = order_unit_label.
  ///
  /// In en, this message translates to:
  /// **'{minimum, plural, =1{Your order still needs at least 1 paid carton.} other{Your order still needs at least {minimum} paid {label}.}}'**
  String freeSizeMinNote(int minimum, String label);

  /// Size picker row: the server's MRP of one carton.
  ///
  /// In en, this message translates to:
  /// **'Worth {amount}'**
  String freeSizeWorth(String amount);

  /// Size picker button: applies the reward with the chosen size. count = the reward's quantity.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{Add free carton} other{Add {count} free cartons}}'**
  String freeSizeConfirm(int count);

  /// Size picker: the store sells no water size in stock.
  ///
  /// In en, this message translates to:
  /// **'No sizes are available at this store right now.'**
  String get freeSizeEmpty;

  /// Size picker: no store selected yet.
  ///
  /// In en, this message translates to:
  /// **'Choose your delivery location to pick a size'**
  String get freeSizeNeedsLocation;

  /// Size picker: one reward or one coupon per order.
  ///
  /// In en, this message translates to:
  /// **'This replaces coupon {code} on your cart.'**
  String freeSizeReplacesCoupon(String code);

  /// Reward apply refused: COUPON_NOT_ELIGIBLE reason MIN_ORDER_UNITS. count = details.units_to_unlock, minimum = details.min_order_units, label = order_unit_label.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{Add 1 more to use this reward (minimum {minimum} paid {label})} other{Add {count} more {label} to use this reward (minimum {minimum} paid {label})}}'**
  String rewardNeedsUnits(int count, int minimum, String label);

  /// Reward apply refused: COUPON_NOT_ELIGIBLE reason FREE_VARIANT_UNAVAILABLE.
  ///
  /// In en, this message translates to:
  /// **'This size is not available for your free carton here. Choose another size.'**
  String get rewardSizeUnavailable;

  /// Size picker button after MIN_ORDER_UNITS: closes the sheet and opens all products.
  ///
  /// In en, this message translates to:
  /// **'Add cartons'**
  String get rewardAddCartons;

  /// Snackbar after a free-carton reward is applied. count = the reward's quantity from the server.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{Free carton added to your cart} other{{count} free cartons added to your cart}}'**
  String freeCartonsAdded(int count);

  /// Reward apply refused with COUPON_NOT_ELIGIBLE reason FREE_VARIANT_UNAVAILABLE when the store has a fixed free size (ADR 0003), so there is no other size to choose.
  ///
  /// In en, this message translates to:
  /// **'The free carton size is not available at this store right now. Please try again later.'**
  String get rewardFixedSizeUnavailable;

  /// Reward card title when the server names the free size (ADR 0003), e.g. 2 free cartons · 1 L × 12. count = quantity, size = free_variant.name.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{1 free carton · {size}} other{{count} free cartons · {size}}}'**
  String freeCartonsOfSize(int count, String size);

  /// Tag on a free carton line (cart, checkout, order).
  ///
  /// In en, this message translates to:
  /// **'FREE'**
  String get freeTag;

  /// Free line source: the volume offer. every = free_offer.every (e.g. 10).
  ///
  /// In en, this message translates to:
  /// **'Buy {every} get 1 free'**
  String freeSourceVolume(int every);

  /// Free line source: the volume offer when its number is not known (orders).
  ///
  /// In en, this message translates to:
  /// **'Free with your order'**
  String get freeSourceVolumeGeneric;

  /// Free line source: a free-carton reward.
  ///
  /// In en, this message translates to:
  /// **'Reward'**
  String get freeSourceReward;

  /// Free line: how many free cartons.
  ///
  /// In en, this message translates to:
  /// **'Qty {count}'**
  String freeLineQuantity(int count);

  /// Screen reader label of a free line. amount = the server's value (MRP x quantity).
  ///
  /// In en, this message translates to:
  /// **'{name} {variant}, {count} free, worth {amount}'**
  String freeLineSemantics(
    String name,
    String variant,
    int count,
    String amount,
  );

  /// Order free line: free cartons the store could not supply (dropped, nothing to refund).
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{1 free carton could not be supplied} other{{count} free cartons could not be supplied}}'**
  String freeLineUnavailable(int count);

  /// Cart free-offer banner headline when the order already earns free cartons. count = free_offer.free_units.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{You get 1 free carton with this order!} other{You get {count} free cartons with this order!}}'**
  String freeOfferEarned(int count);

  /// Cart free-offer banner: the store's fixed free size (ADR 0003). size = free_offer.free_variant product and size, e.g. Jivo Water 1 L × 12.
  ///
  /// In en, this message translates to:
  /// **'Free carton size: {size}'**
  String freeOfferSizeHint(String size);

  /// Cart nudge when the server sends no message text. count = free_offer.units_to_next_free, label = order_unit_label.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{Add 1 more to get 1 more free} other{Add {count} more {label} to get 1 more free}}'**
  String freeOfferNudge(int count, String label);

  /// Bill row: the value of the free cartons (free_items_value), shown struck out and FREE.
  ///
  /// In en, this message translates to:
  /// **'Free cartons'**
  String get billFreeCartons;

  /// Screen reader label of the free cartons bill row.
  ///
  /// In en, this message translates to:
  /// **'Free cartons worth {amount}, free'**
  String billFreeCartonsSemantics(String amount);

  /// Cart coupon row when a free-carton reward is on the cart.
  ///
  /// In en, this message translates to:
  /// **'Free carton reward applied'**
  String get couponFreeCartonApplied;

  /// Cart coupon row subtitle for a free-carton reward. count = the coupon's free_quantity.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{Your free carton is in the items above} other{Your {count} free cartons are in the items above}}'**
  String couponFreeCartonInOrder(int count);

  /// Coupon sheet: what a free-carton reward gives when the store has no fixed free size. count = free_quantity.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{Get 1 free carton. Pick a size when you apply it.} other{Get {count} free cartons. Pick a size when you apply them.}}'**
  String couponFreeCartonOffer(int count);

  /// Coupon sheet: what a free-carton reward gives when the store has a fixed free size (ADR 0003; no size to pick). count = free_quantity.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{Get 1 free carton.} other{Get {count} free cartons.}}'**
  String couponFreeCartonsFixed(int count);

  /// Checkout: heading above the free lines.
  ///
  /// In en, this message translates to:
  /// **'Free cartons'**
  String get checkoutFreeCartonsTitle;

  /// Account row with a non-rupee reward. reward = e.g. 1 free carton.
  ///
  /// In en, this message translates to:
  /// **'Refer & earn {reward}'**
  String referAndEarnReward(String reward);

  /// Referral headline for a free-carton reward. reward = e.g. 1 free carton.
  ///
  /// In en, this message translates to:
  /// **'Invite a friend. You and your friend each get {reward}'**
  String referralHeadlineReward(String reward);

  /// Referral rule 3 for a free-carton reward. reward = e.g. 1 free carton, days = reward_validity_days.
  ///
  /// In en, this message translates to:
  /// **'{days, plural, =1{When their first order is delivered, you and your friend each get {reward}. Use it within 1 day.} other{When their first order is delivered, you and your friend each get {reward}. Use it within {days} days.}}'**
  String referralStep3Reward(String reward, int days);

  /// After entering a friend's code, free-carton reward.
  ///
  /// In en, this message translates to:
  /// **'Code applied. You and your friend will each get {reward} after your first delivery.'**
  String referralAppliedReward(String reward);

  /// Joined-with card, PENDING, free-carton reward.
  ///
  /// In en, this message translates to:
  /// **'You and your friend will each get {reward} after your first delivery.'**
  String referralStatusPendingReward(String reward);

  /// Joined-with card, REWARDED, free-carton reward. No number: a reward keeps the quantity it was given with (ADR 0003), which can differ from today's reward_quantity.
  ///
  /// In en, this message translates to:
  /// **'Your reward is in Rewards. Tap Use there to add it to your cart.'**
  String get referralStatusRewardedReward;

  /// Checkout card body, free-carton reward.
  ///
  /// In en, this message translates to:
  /// **'Enter it before you place this order. You and your friend each get {reward} after it is delivered.'**
  String referralPromptBodyReward(String reward);

  /// Label of the Phone / Email choice on the login screen.
  ///
  /// In en, this message translates to:
  /// **'Log in with'**
  String get loginWith;

  /// Login choice: phone OTP.
  ///
  /// In en, this message translates to:
  /// **'Phone'**
  String get loginMethodPhone;

  /// Login choice: email OTP.
  ///
  /// In en, this message translates to:
  /// **'Email'**
  String get loginMethodEmail;

  /// Login screen helper text, email sign-in.
  ///
  /// In en, this message translates to:
  /// **'Enter your email address to get an OTP.'**
  String get loginSubtitleEmail;

  /// Required email field label (email sign-in and adding an email).
  ///
  /// In en, this message translates to:
  /// **'Email address'**
  String get emailAddressLabel;

  /// OTP screen heading, email.
  ///
  /// In en, this message translates to:
  /// **'Verify your email'**
  String get otpTitleEmail;

  /// Under the OTP field when the code went by email.
  ///
  /// In en, this message translates to:
  /// **'Can\'t find it? Check your spam or promotions folder.'**
  String get otpEmailSpamHint;

  /// Goes back to the email entry.
  ///
  /// In en, this message translates to:
  /// **'Change email'**
  String get changeEmail;

  /// Badge next to a verified email on the account screen.
  ///
  /// In en, this message translates to:
  /// **'Verified'**
  String get accountEmailVerified;

  /// Account screen when the user signed up by email.
  ///
  /// In en, this message translates to:
  /// **'No mobile number added'**
  String get accountNoPhone;

  /// Opens the add-phone screen.
  ///
  /// In en, this message translates to:
  /// **'Add mobile number'**
  String get addPhone;

  /// Opens the add-email screen.
  ///
  /// In en, this message translates to:
  /// **'Add email'**
  String get addEmail;

  /// Opens the verify-email screen for an unverified email.
  ///
  /// In en, this message translates to:
  /// **'Verify'**
  String get verifyEmailAction;

  /// Add-phone screen heading.
  ///
  /// In en, this message translates to:
  /// **'Add mobile number'**
  String get addPhoneTitle;

  /// Add-phone screen helper text.
  ///
  /// In en, this message translates to:
  /// **'We\'ll send an OTP by SMS to confirm this number.'**
  String get addPhoneSubtitle;

  /// Add/verify-email screen heading.
  ///
  /// In en, this message translates to:
  /// **'Add your email'**
  String get addEmailTitle;

  /// Add-email screen helper text.
  ///
  /// In en, this message translates to:
  /// **'We\'ll send an OTP to this email to confirm it. You can then log in with it too.'**
  String get addEmailSubtitle;

  /// Sends an OTP on the add-phone / add-email screen.
  ///
  /// In en, this message translates to:
  /// **'Send OTP'**
  String get sendOtp;

  /// Snackbar after a phone was verified.
  ///
  /// In en, this message translates to:
  /// **'Mobile number added.'**
  String get phoneAdded;

  /// Snackbar after an email was verified.
  ///
  /// In en, this message translates to:
  /// **'Email verified.'**
  String get emailVerifiedMessage;

  /// Helper under the locked email field of an email-only account.
  ///
  /// In en, this message translates to:
  /// **'You log in with this email, so it can\'t be changed here.'**
  String get emailSignInNotEditable;

  /// Checkout blocker for a customer without a phone whose address has no receiver phone.
  ///
  /// In en, this message translates to:
  /// **'Add a mobile number to this address so the delivery partner can call you.'**
  String get checkoutContactPhoneNeeded;

  /// Checkout button: opens the address to add a receiver phone.
  ///
  /// In en, this message translates to:
  /// **'Add mobile number'**
  String get addContactPhone;

  /// Address form: receiver phone required for an account without a phone.
  ///
  /// In en, this message translates to:
  /// **'Enter a mobile number so the delivery partner can reach you.'**
  String get receiverPhoneRequired;

  /// Home v3 header headline. Followed by homeHeadlineEta when the ETA is known.
  ///
  /// In en, this message translates to:
  /// **'Pure water at your door'**
  String get homeHeadlineLead;

  /// Home v3 header headline, highlighted part: the store's real ETA (formatDeliveryPromise, e.g. 24 hours).
  ///
  /// In en, this message translates to:
  /// **'in {duration}'**
  String homeHeadlineEta(String duration);

  /// Home live order card: small label above the arrival time.
  ///
  /// In en, this message translates to:
  /// **'Arriving by'**
  String get homeArrivingByLabel;

  /// Home live order card progress step 2.
  ///
  /// In en, this message translates to:
  /// **'Packed'**
  String get homeStepPacked;

  /// Home live order card: screen-reader text for the progress bar.
  ///
  /// In en, this message translates to:
  /// **'Progress: {step}'**
  String homeOrderProgressSemantics(String step);

  /// Home quick action: opens Refer & earn.
  ///
  /// In en, this message translates to:
  /// **'Refer'**
  String get homeQuickRefer;

  /// Home quick action: opens Help & support.
  ///
  /// In en, this message translates to:
  /// **'Help'**
  String get homeQuickHelp;

  /// Home: label of the card with the customer's last-ordered product (shown in capitals).
  ///
  /// In en, this message translates to:
  /// **'Your usual'**
  String get homeYourUsual;

  /// Home Your usual card: the server's carton price.
  ///
  /// In en, this message translates to:
  /// **'{price} per carton'**
  String homePerCartonPrice(String price);

  /// Home Your usual card: adds one carton of the product to the cart.
  ///
  /// In en, this message translates to:
  /// **'Reorder'**
  String get homeReorder;

  /// Screen-reader label of the Reorder button.
  ///
  /// In en, this message translates to:
  /// **'Reorder {name}: add one carton to the cart'**
  String homeReorderSemantics(String name);

  /// Snackbar after Reorder added the product.
  ///
  /// In en, this message translates to:
  /// **'Added to cart'**
  String get homeReorderAdded;

  /// Home referral banner: small label (shown in capitals).
  ///
  /// In en, this message translates to:
  /// **'Refer a friend'**
  String get homeReferEyebrow;

  /// Home referral banner headline. reward = e.g. 1 free carton or ₹90 off.
  ///
  /// In en, this message translates to:
  /// **'You both get {reward}'**
  String homeReferHeadline(String reward);

  /// Home referral banner: when the reward is given.
  ///
  /// In en, this message translates to:
  /// **'When your friend\'s first order is delivered'**
  String get homeReferBody;

  /// Home referral banner button: opens Refer & earn.
  ///
  /// In en, this message translates to:
  /// **'Invite now'**
  String get homeReferCta;

  /// Home all-products filter chip: every pack size.
  ///
  /// In en, this message translates to:
  /// **'All'**
  String get homeFilterAll;

  /// Screen-reader label of a pack-size filter chip.
  ///
  /// In en, this message translates to:
  /// **'Show {size} products'**
  String homeFilterSemantics(String size);

  /// Home trust strip: the store's ETA (formatDeliveryPromise, e.g. 24 hours).
  ///
  /// In en, this message translates to:
  /// **'Delivery in {duration}'**
  String homeTrustDeliveryMinutes(String duration);

  /// Home trust strip when the ETA is not known.
  ///
  /// In en, this message translates to:
  /// **'Home delivery'**
  String get homeTrustDelivery;

  /// Home trust strip.
  ///
  /// In en, this message translates to:
  /// **'Live order tracking'**
  String get homeTrustTracking;

  /// Home trust strip.
  ///
  /// In en, this message translates to:
  /// **'Cash on delivery'**
  String get homeTrustCod;

  /// Home all products: the chosen size filter has no products.
  ///
  /// In en, this message translates to:
  /// **'No products in this size right now.'**
  String get homeProductsFilteredEmpty;

  /// Home: button under the short all-products grid; opens the full product list.
  ///
  /// In en, this message translates to:
  /// **'See all products'**
  String get homeSeeAllProducts;

  /// Refer & earn: opens the phone's share sheet (WhatsApp, SMS, ...) with the server's share message, which ends with the referral link.
  ///
  /// In en, this message translates to:
  /// **'Share link'**
  String get referralShareLink;

  /// Subject line when the invite is shared by email.
  ///
  /// In en, this message translates to:
  /// **'Join me on Jivo Quick Commerce'**
  String get referralShareSubject;

  /// Refer & earn: label above the customer's referral link.
  ///
  /// In en, this message translates to:
  /// **'Your invite link'**
  String get referralYourLink;

  /// Refer & earn: copies the referral link.
  ///
  /// In en, this message translates to:
  /// **'Copy link'**
  String get referralCopyLink;

  /// Snackbar after Copy link.
  ///
  /// In en, this message translates to:
  /// **'Link copied'**
  String get referralLinkCopied;

  /// Screen reader label of the referral link.
  ///
  /// In en, this message translates to:
  /// **'Your invite link: {link}'**
  String referralLinkSemantics(String link);

  /// Snackbar after a friend's code from an invite link was applied automatically after sign-in. details = e.g. 'You and your friend will each get 2 free cartons after your first delivery.'
  ///
  /// In en, this message translates to:
  /// **'Code {code} added. {details}'**
  String referralLinkApplied(String code, String details);

  /// Snackbar when the code from an invite link is unknown to the server.
  ///
  /// In en, this message translates to:
  /// **'The invite code {code} didn\'t work. You can enter another code in Refer & earn.'**
  String referralLinkInvalid(String code);

  /// Under 'Have a referral code?': fills the field with a code copied to the clipboard (e.g. from the invite page on iPhone).
  ///
  /// In en, this message translates to:
  /// **'Paste code'**
  String get referralPasteCode;

  /// Paste code tapped, but the clipboard has no code-shaped text.
  ///
  /// In en, this message translates to:
  /// **'No referral code to paste. Copy your friend\'s code first.'**
  String get referralPasteNoCode;
}

class _AppLocalizationsDelegate
    extends LocalizationsDelegate<AppLocalizations> {
  const _AppLocalizationsDelegate();

  @override
  Future<AppLocalizations> load(Locale locale) {
    return SynchronousFuture<AppLocalizations>(lookupAppLocalizations(locale));
  }

  @override
  bool isSupported(Locale locale) =>
      <String>['en'].contains(locale.languageCode);

  @override
  bool shouldReload(_AppLocalizationsDelegate old) => false;
}

AppLocalizations lookupAppLocalizations(Locale locale) {
  // Lookup logic when only language code is specified.
  switch (locale.languageCode) {
    case 'en':
      return AppLocalizationsEn();
  }

  throw FlutterError(
    'AppLocalizations.delegate failed to load unsupported locale "$locale". This is likely '
    'an issue with the localizations generation tool. Please file an issue '
    'on GitHub with a reproducible sample app and the gen-l10n configuration '
    'that was used.',
  );
}
