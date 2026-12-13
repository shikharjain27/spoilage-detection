/**
 * Internationalization (i18n) Dictionary for Sell-First Advisor
 * Languages: English (en), Hindi (hi), Kannada (kn)
 * Zero hardcoded UI strings in components — all text comes from t(key, vars).
 */

window.I18N = {
  en: {
    app_name: "Sell-First Advisor",
    source_live: "Live",
    btn_export_csv: "Export CSV",
    updated_ago: "Updated {time}",
    updated_just_now: "Updated just now",
    data_old_warning: "Data is old",
    incomplete_data_warning: "Incomplete data",
    waiting_for_data: "Waiting for data",

    // Navigation
    nav_home: "Home",
    nav_batches: "Batches",
    nav_alerts: "Alerts",
    nav_settings: "Settings",

    // Status labels (always color + icon + word)
    status_sell_today: "Sell today",
    status_sell_soon: "Sell soon",
    status_fine: "Fine",
    status_waiting: "Waiting for data",
    advice_waiting: "Waiting for sensor or camera data.",

    // Ripeness stages in plain words
    stage_green: "Green",
    stage_yellow: "Yellow",
    stage_ripe: "Ripe",
    stage_overripe: "Overripe",
    stage_spoiling: "Spoiling",

    // Air quality in plain words
    air_normal: "Normal",
    air_rising: "Rising",
    air_high: "High",

    // Page 1: Home
    sell_first_eyebrow: "SELL FIRST",
    hero_summary: "{name} – about {days} days left",
    recommend_template: "Sell {batch} first. About {days} days left.",
    days_left_short: "{days} days",
    days_left_long: "{days} days left",
    btn_mark_sold: "Mark as sold",
    btn_view_batch: "View batch",
    btn_add_batch: "+ Add batch",
    your_batches_title: "Your batches (ranked by urgency)",
    storage_room_title: "Storage room now",
    label_temp: "Temperature",
    label_pressure: "Pressure",
    label_air: "Air",
    latest_alerts_title: "Latest alerts",
    btn_see_all_alerts: "See all alerts",
    empty_batches: "No batches yet. Add your first batch.",
    loading_text: "Loading...",
    sensor_fault_msg: "Camera not responding. Showing last photo.",

    // Page 2: Batch Detail
    btn_back: "← Back",
    btn_edit_batch: "Edit batch",
    photo_history_title: "Photo history",
    advice_sell_today: "Sell today or move to a cooler spot.",
    advice_sell_soon: "Plan to sell in the next 2 to 3 days.",
    advice_fine: "Keep in cool, airy storage.",
    chart_weight_lost: "Weight lost (last 7 days)",
    chart_weight_lost_cap: "Water loss from the bananas over time.",
    chart_days_left: "Days left over time",
    chart_days_left_cap: "How remaining shelf life changed this week.",
    chart_ambient: "Storage room temperature & pressure",
    chart_ambient_cap: "Shared room conditions affecting all batches.",
    how_we_know_title: "How we know",
    how_we_know_body: "We combine three simple checks: the latest photo color, how much weight the tray lost, and the storage room warmth and air.",

    // Page 3: Batches (Manage)
    tab_active: "Active",
    tab_sold: "Sold",
    form_add_title: "Add batch",
    form_edit_title: "Edit batch",
    field_name: "Batch name",
    field_product: "Product",
    product_banana: "Banana",
    field_weight: "Weight (grams)",
    field_start_date: "Start date",
    field_tray: "Tray position",
    field_ripeness: "Starting ripeness (optional)",
    btn_save: "Save batch",
    btn_cancel: "Cancel",
    btn_edit: "Edit",
    btn_delete: "Delete",
    confirm_delete: "Delete this batch?",
    sold_on: "Sold on {date}",
    empty_sold: "No sold batches yet.",

    // Page 4: Alerts
    filter_all: "All",
    filter_sell_today: "Sell today",
    filter_data_problems: "Data problems",
    settings_title: "Notification settings",
    toggle_sound: "Alert sound / notifications",
    label_language: "Language",
    no_alerts: "No alerts right now.",
  },

  hi: {
    app_name: "सेल-फर्स्ट सलाहकार",
    source_live: "लाइव",
    btn_export_csv: "CSV निर्यात",
    updated_ago: "{time} पहले अपडेट किया गया",
    updated_just_now: "अभी अपडेट किया गया",
    data_old_warning: "डेटा पुराना है",
    incomplete_data_warning: "अधूरा डेटा",
    waiting_for_data: "डेटा की प्रतीक्षा है",

    nav_home: "होम",
    nav_batches: "बैच",
    nav_alerts: "अलर्ट",
    nav_settings: "सेटिंग्स",

    status_sell_today: "आज बेचें",
    status_sell_soon: "जल्द बेचें",
    status_fine: "ठीक है",
    status_waiting: "डेटा की प्रतीक्षा है",
    advice_waiting: "सेंसर या कैमरे के डेटा की प्रतीक्षा है।",

    stage_green: "हरा",
    stage_yellow: "पीला",
    stage_ripe: "पका हुआ",
    stage_overripe: "अधिक पका",
    stage_spoiling: "खराब हो रहा",

    air_normal: "सामान्य",
    air_rising: "बढ़ रहा है",
    air_high: "अधिक",

    sell_first_eyebrow: "पहले बेचें",
    hero_summary: "{name} – लगभग {days} दिन बाकी",
    recommend_template: "{batch} को पहले बेचें। लगभग {days} दिन बाकी हैं।",
    days_left_short: "{days} दिन",
    days_left_long: "{days} दिन बाकी",
    btn_mark_sold: "बिका हुआ चिह्नित करें",
    btn_view_batch: "बैच देखें",
    btn_add_batch: "+ बैच जोड़ें",
    your_batches_title: "आपके बैच (प्राथमिकता के अनुसार)",
    storage_room_title: "गोदाम की स्थिति",
    label_temp: "तापमान",
    label_pressure: "वायु दाब",
    label_air: "हवा",
    latest_alerts_title: "ताज़ा अलर्ट",
    btn_see_all_alerts: "सभी अलर्ट देखें",
    empty_batches: "अभी कोई बैच नहीं है। अपना पहला बैच जोड़ें।",
    loading_text: "लोड हो रहा है...",
    sensor_fault_msg: "कैमरा काम नहीं कर रहा। पिछली फोटो दिख रही है।",

    btn_back: "← वापस",
    btn_edit_batch: "बैच बदलें",
    photo_history_title: "फोटो इतिहास",
    advice_sell_today: "आज ही बेचें या ठंडी जगह पर रखें।",
    advice_sell_soon: "अगले 2 से 3 दिनों में बेचने की योजना बनाएं।",
    advice_fine: "ठंडी और हवादार जगह पर रखें।",
    chart_weight_lost: "वजन में कमी (पिछले 7 दिन)",
    chart_weight_lost_cap: "समय के साथ केलों से पानी की कमी।",
    chart_days_left: "बाकी दिन (समय के साथ)",
    chart_days_left_cap: "इस सप्ताह बचे हुए दिनों में बदलाव।",
    chart_ambient: "गोदाम का तापमान और वायु दाब",
    chart_ambient_cap: "सभी बैचों को प्रभावित करने वाली कमरे की स्थिति।",
    how_we_know_title: "हमें कैसे पता चलता है",
    how_we_know_body: "हम तीन सरल जांच मिलाते हैं: ताज़ा फोटो का रंग, ट्रे का वजन घटना, और कमरे की गर्मी व हवा।",

    tab_active: "सक्रिय",
    tab_sold: "बिक चुके",
    form_add_title: "नया बैच जोड़ें",
    form_edit_title: "बैच संपादित करें",
    field_name: "बैच का नाम",
    field_product: "उत्पाद",
    product_banana: "केला",
    field_weight: "वजन (ग्राम)",
    field_start_date: "शुरुआती तारीख",
    field_tray: "ट्रे नंबर",
    field_ripeness: "शुरुआती पकाव (वैकल्पिक)",
    btn_save: "सेव करें",
    btn_cancel: "रद्द करें",
    btn_edit: "बदलें",
    btn_delete: "हटाएं",
    confirm_delete: "क्या इस बैच को हटाना है?",
    sold_on: "{date} को बिका",
    empty_sold: "अभी कोई बिका हुआ बैच नहीं है।",

    filter_all: "सभी",
    filter_sell_today: "आज बेचें",
    filter_data_problems: "डेटा समस्याएं",
    settings_title: "अलर्ट सेटिंग्स",
    toggle_sound: "अलर्ट आवाज़ / सूचनाएं",
    label_language: "भाषा",
    no_alerts: "अभी कोई अलर्ट नहीं है।",
  },

  kn: {
    app_name: "ಮೊದಲು ಮಾರಾಟ ಸಲಹೆಗಾರ",
    source_live: "ಲೈವ್",
    btn_export_csv: "CSV ರಫ್ತು",
    updated_ago: "{time} ಹಿಂದೆ ನವೀಕರಿಸಲಾಗಿದೆ",
    updated_just_now: "ಈಗಷ್ಟೇ ನವೀಕರಿಸಲಾಗಿದೆ",
    data_old_warning: "ಡೇಟಾ ಹಳೆಯದಾಗಿದೆ",
    incomplete_data_warning: "ಅಪೂರ್ಣ ಡೇಟಾ",
    waiting_for_data: "ಡೇಟಾಗಾಗಿ ಕಾಯುತ್ತಿದೆ",

    nav_home: "ಮುಖಪುಟ",
    nav_batches: "ಬ್ಯಾಚ್‌ಗಳು",
    nav_alerts: "ಎಚ್ಚರಿಕೆಗಳು",
    nav_settings: "ಸೆಟ್ಟಿಂಗ್‌ಗಳು",

    status_sell_today: "ಇಂದೇ ಮಾರಿ",
    status_sell_soon: "ಶೀಘ್ರ ಮಾರಿ",
    status_fine: "ಚೆನ್ನಾಗಿದೆ",
    status_waiting: "ಡೇಟಾಗಾಗಿ ಕಾಯುತ್ತಿದೆ",
    advice_waiting: "ಸೆನ್ಸರ್ ಅಥವಾ ಕ್ಯಾಮೆರಾ ಡೇಟಾಗಾಗಿ ಕಾಯುತ್ತಿದೆ.",

    stage_green: "ಹಸಿರು",
    stage_yellow: "ಹಳದಿ",
    stage_ripe: "ಹಣ್ಣಾಗಿದೆ",
    stage_overripe: "ಹೆಚ್ಚು ಹಣ್ಣಾಗಿದೆ",
    stage_spoiling: "ಹಾಳಾಗುತ್ತಿದೆ",

    air_normal: "ಸಾಮಾನ್ಯ",
    air_rising: "ಹೆಚ್ಚುತ್ತಿದೆ",
    air_high: "ಹೆಚ್ಚು",

    sell_first_eyebrow: "ಮೊದಲು ಮಾರಿ",
    hero_summary: "{name} – ಸುಮಾರು {days} ದಿನ ಬಾಕಿ",
    recommend_template: "ಮೊದಲು {batch} ಮಾರಿ. ಸುಮಾರು {days} ದಿನ ಬಾಕಿ ಇದೆ.",
    days_left_short: "{days} ದಿನ",
    days_left_long: "{days} ದಿನ ಬಾಕಿ",
    btn_mark_sold: "ಮಾರಾಟವಾಗಿದೆ ಎಂದು ಗುರುತಿಸಿ",
    btn_view_batch: "ಬ್ಯಾಚ್ ನೋಡಿ",
    btn_add_batch: "+ ಬ್ಯಾಚ್ ಸೇರಿಸಿ",
    your_batches_title: "ನಿಮ್ಮ ಬ್ಯಾಚ್‌ಗಳು (ತುರ್ತು ಕ್ರಮದಲ್ಲಿ)",
    storage_room_title: "ಸಂಗ್ರಹ ಕೊಠಡಿ ಈಗ",
    label_temp: "ಉಷ್ಣತೆ",
    label_pressure: "ಒತ್ತಡ",
    label_air: "ಗಾಳಿ",
    latest_alerts_title: "ಇತ್ತೀಚಿನ ಎಚ್ಚರಿಕೆಗಳು",
    btn_see_all_alerts: "ಎಲ್ಲಾ ಎಚ್ಚರಿಕೆಗಳನ್ನು ನೋಡಿ",
    empty_batches: "ಇನ್ನೂ ಯಾವುದೇ ಬ್ಯಾಚ್ ಇಲ್ಲ. ಮೊದಲ ಬ್ಯಾಚ್ ಸೇರಿಸಿ.",
    loading_text: "ಲೋಡ್ ಆಗುತ್ತಿದೆ...",
    sensor_fault_msg: "ಕ್ಯಾಮೆರಾ ಸ್ಪಂದಿಸುತ್ತಿಲ್ಲ. ಕೊನೆಯ ಫೋಟೋ ತೋರಿಸಲಾಗುತ್ತಿದೆ.",

    btn_back: "← ಹಿಂದೆ",
    btn_edit_batch: "ಬ್ಯಾಚ್ ತಿದ್ದುಪಡಿ",
    photo_history_title: "ಫೋಟೋ ಇತಿಹಾಸ",
    advice_sell_today: "ಇಂದೇ ಮಾರಿ ಅಥವಾ ತಂಪಾದ ಸ್ಥಳಕ್ಕೆ ಸ್ಥಳಾಂತರಿಸಿ.",
    advice_sell_soon: "ಮುಂದಿನ 2-3 ದಿನಗಳಲ್ಲಿ ಮಾರಾಟ ಮಾಡಲು ಯೋಜಿಸಿ.",
    advice_fine: "ತಂಪಾದ ಗಾಳಿಯಾಡುವ ಸ್ಥಳದಲ್ಲಿ ಇಡಿ.",
    chart_weight_lost: "ತೂಕ ನಷ್ಟ (ಕಳೆದ 7 ದಿನಗಳು)",
    chart_weight_lost_cap: "ಸಮಯದೊಂದಿಗೆ ಬಾಳೆಹಣ್ಣಿನ ತೇವಾಂಶ ಕಡಿಮೆಯಾಗಿದೆ.",
    chart_days_left: "ಉಳಿದ ದಿನಗಳು",
    chart_days_left_cap: "ಈ ವಾರ ಉಳಿದ ದಿನಗಳಲ್ಲಿ ಆದ ಬದಲಾವಣೆ.",
    chart_ambient: "ಕೊಠಡಿಯ ಉಷ್ಣತೆ ಮತ್ತು ಒತ್ತಡ",
    chart_ambient_cap: "ಎಲ್ಲಾ ಬ್ಯಾಚ್‌ಗಳ ಮೇಲೆ ಪರಿಣಾಮ ಬೀರುವ ಕೊಠಡಿಯ ಸ್ಥಿತಿ.",
    how_we_know_title: "ನಮಗೆ ಹೇಗೆ ತಿಳಿಯುತ್ತದೆ",
    how_we_know_body: "ನಾವು ಮೂರು ಸರಳ ಅಂಶಗಳನ್ನು ಬಳಸುತ್ತೇವೆ: ಫೋಟೋ ಬಣ್ಣ, ತೂಕದ ಇಳಿಕೆ, ಮತ್ತು ಕೊಠಡಿಯ ಶಾಖ ಮತ್ತು ಗಾಳಿ.",

    tab_active: "ಸಕ್ರಿಯ",
    tab_sold: "ಮಾರಾಟವಾದವು",
    form_add_title: "ಹೊಸ ಬ್ಯಾಚ್ ಸೇರಿಸಿ",
    form_edit_title: "ಬ್ಯಾಚ್ ತಿದ್ದುಪಡಿ",
    field_name: "ಬ್ಯಾಚ್ ಹೆಸರು",
    field_product: "ಉತ್ಪನ್ನ",
    product_banana: "ಬಾಳೆಹಣ್ಣು",
    field_weight: "ತೂಕ (ಗ್ರಾಂ)",
    field_start_date: "ಪ್ರಾರಂಭದ ದಿನಾಂಕ",
    field_tray: "ಟ್ರೇ ಸ್ಥಾನ",
    field_ripeness: "ಪ್ರಾರಂಭದ ಹಣ್ಣಿನ ಸ್ಥಿತಿ (ಐಚ್ಛಿಕ)",
    btn_save: "ಉಳಿಸಿ",
    btn_cancel: "ರದ್ದುಮಾಡಿ",
    btn_edit: "ತಿದ್ದಿ",
    btn_delete: "ಅಳಿಸಿ",
    confirm_delete: "ಈ ಬ್ಯಾಚ್ ಅನ್ನು ಅಳಿಸಬೇಕೇ?",
    sold_on: "{date} ರಂದು ಮಾರಾಟವಾಯಿತು",
    empty_sold: "ಇನ್ನೂ ಮಾರಾಟವಾದ ಬ್ಯಾಚ್‌ಗಳಿಲ್ಲ.",

    filter_all: "ಎಲ್ಲಾ",
    filter_sell_today: "ಇಂದೇ ಮಾರಿ",
    filter_data_problems: "ಡೇಟಾ ಸಮಸ್ಯೆಗಳು",
    settings_title: "ಸೂಚನೆ ಸೆಟ್ಟಿಂಗ್‌ಗಳು",
    toggle_sound: "ಶಬ್ದ / ಸೂಚನೆಗಳು",
    label_language: "ಭಾಷೆ",
    no_alerts: "ಸದ್ಯಕ್ಕೆ ಯಾವುದೇ ಎಚ್ಚರಿಕೆಗಳಿಲ್ಲ.",
  },
};

window.currentLang = localStorage.getItem("sellfirst_lang") || "en";

window.setLanguage = function (lang) {
  if (window.I18N[lang]) {
    window.currentLang = lang;
    localStorage.setItem("sellfirst_lang", lang);
  }
};

window.t = function (key, vars = {}) {
  const dict = window.I18N[window.currentLang] || window.I18N.en;
  let str = dict[key] || window.I18N.en[key] || key;
  for (const [k, v] of Object.entries(vars)) {
    str = str.replace(new RegExp(`\\{${k}\\}`, "g"), v);
  }
  return str;
};
