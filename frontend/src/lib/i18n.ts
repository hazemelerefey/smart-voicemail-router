/* Bilingual EN / Egyptian Arabic telecom care dictionary with Unicode bidi isolates */

export type Locale = "en" | "ar";

/** Wrap an LTR technical term for clean inline rendering inside Arabic RTL lines. */
export function bidi(term: string): string {
  return `\u2066${term}\u2069`;
}

export const CATEGORY_LABELS: Record<Locale, Record<string, string>> = {
  en: {
    network_and_connectivity: "Network & Connectivity",
    billing_and_charges: "Billing & Charges",
    balance_and_data: "Balance & Data Bundles",
    app_and_account: "Subscriber App & Account",
    branch_and_staff: "Branch & Care Staff",
    no_reply_or_long_wait: "Delayed Follow-up & Wait Time",
    cancellation_request: "Line Cancellation & Retention",
    thanks_or_praise: "Appreciation & Positive Feedback",
    other: "General Subscriber Inquiry",
    offers_and_packages: "Rate Plans & Offers",
    sim_services: "SIM & eSIM Services",
  },
  ar: {
    network_and_connectivity: "الشبكة والتغطية",
    billing_and_charges: "الفواتير والرسوم",
    balance_and_data: "الرصيد وباقات الإنترنت",
    app_and_account: "التطبيق وحساب المشترك",
    branch_and_staff: "الفروع وخدمة العملاء",
    no_reply_or_long_wait: "تأخر الرد والمتابعة",
    cancellation_request: "طلب إلغاء الخط",
    thanks_or_praise: "شكر وإشادة بالخدمة",
    other: "استفسار عام",
    offers_and_packages: "العروض والباقات",
    sim_services: `خدمات الشريحة و ${bidi("eSIM")}`,
  },
};

export const URGENCY_LABELS: Record<Locale, Record<string, string>> = {
  en: { high: "High", medium: "Medium", low: "Low" },
  ar: { high: "عاجل", medium: "متوسط", low: "منخفض" },
};

export const STATE_LABELS: Record<Locale, Record<string, string>> = {
  en: {
    calm: "Calm",
    frustrated: "Frustrated",
    mad: "Mad",
    satisfied: "Satisfied",
    unclear: "Unclear",
  },
  ar: {
    calm: "هادئ",
    frustrated: "محبط",
    mad: "غاضب",
    satisfied: "راضٍ",
    unclear: "غير واضح",
  },
};

export const CHURN_LABELS: Record<Locale, Record<string, string>> = {
  en: { at_risk: "At Risk", not_at_risk: "Not At Risk" },
  ar: { at_risk: "معرض لإلغاء الخط", not_at_risk: "غير معرض للإلغاء" },
};

export const BUCKET_LABELS: Record<Locale, Record<string, string>> = {
  en: { urgent: "Urgent", high: "High", normal: "Normal", low: "Low" },
  ar: { urgent: "عاجل جدا", high: "مرتفع", normal: "عادي", low: "منخفض" },
};

export const STATUS_LABELS: Record<Locale, Record<string, string>> = {
  en: {
    received: "Received",
    processing: "Processing",
    ready: "Ready",
    unassigned: "Unassigned",
    in_progress: "In Progress",
    follow_up: "Needs Follow-Up",
    resolved: "Resolved",
    closed: "Closed",
    failed: "Failed",
  },
  ar: {
    received: "تم الاستلام",
    processing: "قيد المعالجة",
    ready: "جاهز للمعاودة",
    unassigned: "غير معين",
    in_progress: "جاري المتابعة",
    follow_up: "تحت المتابعة",
    resolved: "تم الحل",
    closed: "مغلق",
    failed: "فشل المعالجة",
  },
};

export const SKILL_LABELS: Record<Locale, Record<string, string>> = {
  en: {
    Network: "Network Care",
    Billing: "Billing & Bundles Care",
    General: "Subscriber & Retention Care",
  },
  ar: {
    Network: "فريق رعاية الشبكة",
    Billing: "فريق الفواتير والباقات",
    General: "فريق رعاية المشتركين والاستبقاء",
  },
};

export const REVIEW_REASON_LABELS: Record<Locale, Record<string, string>> = {
  en: {
    low_confidence: "Unclear Issue Details",
    uncertain_transcript: "Unclear Voicemail Audio",
    missing_label: "Incomplete Case Details",
    invalid_label: "Needs Category Verification",
    no_eligible_agent: "No Available Specialist",
    processing_error: "Audio Processing Issue",
    kill_switch_active: "Auto Assignment Paused",
    supervisor_requested: "Supervisor Review Needed",
    weekly_quality_sample: "Routine Quality Check",
  },
  ar: {
    low_confidence: "تفاصيل الشكوى غير واضحة",
    uncertain_transcript: "جودة الصوت تحتاج مراجعة",
    missing_label: "بيانات الحالة غير مكتملة",
    invalid_label: "تحتاج تأكيد نوع الشكوى",
    no_eligible_agent: "لا يوجد موظف متاح حاليا",
    processing_error: "تعذر تجهيز الصوت تلقائيا",
    kill_switch_active: "التوزيع التلقائي متوقف مؤقتا",
    supervisor_requested: "مراجعة مطلوبة من المشرف",
    weekly_quality_sample: "مراجعة جودة دورية",
  },
};

export const FIELD_LABELS: Record<Locale, Record<string, string>> = {
  en: {
    complaint_category: "Complaint Category",
    complaint_urgency: "Complaint Urgency",
    customer_state: "Customer State",
    churn_risk: "Churn Risk",
  },
  ar: {
    complaint_category: "فئة الشكوى",
    complaint_urgency: "درجة الاستعجال",
    customer_state: "حالة المشترك",
    churn_risk: "خطر فقدان المشترك",
  },
};

export const LANGUAGE_MIX_LABELS: Record<Locale, Record<string, string>> = {
  en: {
    arabic: "Egyptian Arabic",
    arabic_only: "Egyptian Arabic",
    english_telecom_terms: "Arabic + English Telecom Terms",
    arabic_with_english_telecom_terms: "Arabic + English Telecom Terms",
    mixed: "Mixed Arabic / English",
  },
  ar: {
    arabic: "عربي مصري",
    arabic_only: "عربي مصري",
    english_telecom_terms: "عربي مع مصطلحات اتصالات إنجليزية",
    arabic_with_english_telecom_terms: "عربي مع مصطلحات اتصالات إنجليزية",
    mixed: "مختلط عربي وإنجليزي",
  },
};

export const UI_COPY = {
  en: {
    appName: "SVR Care",
    orgName: "Egypt Telecom Care",
    skipToMain: "Skip to main content",
    navQueue: "Department Cases",
    navMyTickets: "My Cases",
    navResolvedCases: "Resolved Cases",
    navFollowUpQueue: "Follow-Up Cases",
    navAssistant: "AI Assistant",
    navReviewQueue: "Needs Review",
    navEvaluation: "Service Quality",
    navAuditLog: "Activity Log",
    navAgents: "Team Roster",
    navSettings: "Call Center Settings",
    navSectionOps: "Operations",
    navSectionAdmin: "Management",
    wsConnected: "Connected",
    wsReconnecting: "Connecting",
    wsOffline: "Offline",
    killSwitchBanner:
      "Auto assignment is paused. New customer voicemails are placed in Needs Review for supervisor assignment.",
    manageKillSwitch: "Manage in Settings",
    themeLight: "Light",
    themeDark: "Dark",
    signOut: "Sign out",
    privacy: "Privacy",
    terms: "Terms",
    intakeOpen: "New Voicemail",
    intakeTitle: "New Customer Voicemail",
    intakeSub: "Upload a recorded voicemail or record directly to create a prioritized customer case.",
    intakeTabUpload: "Upload File",
    intakeTabRecord: "Record Audio",
    intakeSpec: "Accepted: WAV, MP3, or M4A up to 25 MB and 60 seconds.",
    intakeSubmit: "Create Case",
    intakeSubmitting: "Submitting...",
    allBuckets: "All",
    searchPlaceholder: "Search customer cases",
    filterCategory: "Issue Type",
    filterStatus: "Status",
    filterAgent: "Specialist",
    filterReason: "Review Reason",
    allOption: "All",
    unassignedOption: "Unassigned",
    previous: "Previous",
    next: "Next",
    loading: "Loading data...",
    noTickets: "No customer cases match the current filters.",
    modelOutput: "Suggested details",
    humanCorrection: "Verified details",
    neverSentAuto: "This greeting is only a voice call guide for the specialist and is never sent automatically.",
    copyScript: "Copy Greeting",
    copied: "Copied",
    previewCorrection: "Preview Reassignment",
    confirmCorrection: "Save Changes",
    cancel: "Cancel",
    confirm: "Confirm",
    saveChanges: "Save Changes",
    backToQueue: "Back to Cases",
  },
  ar: {
    appName: `رعاية ${bidi("SVR")}`,
    orgName: "رعاية عملاء الاتصالات - مصر",
    skipToMain: "تخطي إلى المحتوى الرئيسي",
    navQueue: "حالات القسم",
    navMyTickets: "حالاتي",
    navResolvedCases: "الحالات المحلولة",
    navFollowUpQueue: "قيد المتابعة",
    navAssistant: "المساعد الذكي",
    navReviewQueue: "تحتاج مراجعة",
    navEvaluation: "جودة الخدمة",
    navAuditLog: "سجل النشاط",
    navAgents: "دليل الموظفين",
    navSettings: "إعدادات التشغيل",
    navSectionOps: "التشغيل اليومي",
    navSectionAdmin: "الإدارة",
    wsConnected: "متصل",
    wsReconnecting: "جاري الاتصال",
    wsOffline: "غير متصل",
    killSwitchBanner:
      "التوزيع التلقائي متوقف مؤقتا. تصل الرسائل الصوتية الجديدة إلى قائمة المراجعة لتوزيعها يدويا.",
    manageKillSwitch: "إدارة الإعدادات",
    themeLight: "فاتح",
    themeDark: "داكن",
    signOut: "تسجيل الخروج",
    privacy: "الخصوصية",
    terms: "الشروط",
    intakeOpen: "رسالة صوتية جديدة",
    intakeTitle: "تسجيل شكوى عميل جديدة",
    intakeSub: "ارفع ملفا صوتيا أو سجل مباشرة لإنشاء حالة عميل وتوجيهها للمختص المناسب.",
    intakeTabUpload: "رفع ملف",
    intakeTabRecord: "تسجيل صوتي",
    intakeSpec: `الصيغ المقبولة: ${bidi("WAV / MP3 / M4A")} حتى ${bidi("25 MB")} و ${bidi("60")} ثانية.`,
    intakeSubmit: "إنشاء الحالة",
    intakeSubmitting: "جاري الإرسال...",
    allBuckets: "الكل",
    searchPlaceholder: "ابحث في الشكاوى",
    filterCategory: "نوع الشكوى",
    filterStatus: "الحالة",
    filterAgent: "الموظف المختص",
    filterReason: "سبب المراجعة",
    allOption: "الكل",
    unassignedOption: "غير معين",
    previous: "السابق",
    next: "التالي",
    loading: "جاري تحميل البيانات...",
    noTickets: "لا توجد حالات مطابقة للبحث الحالي.",
    modelOutput: "التصنيف المقترح",
    humanCorrection: "تصحيح المشرف",
    neverSentAuto: "هذه الجملة للاستخدام الصوتي من الموظف أثناء المكالمة فقط ولا ترسل للعميل تلقائيا.",
    copyScript: "نسخ الجملة",
    copied: "تم النسخ",
    previewCorrection: "معاينة التوجيه الجديد",
    confirmCorrection: "حفظ التعديلات",
    cancel: "إلغاء",
    confirm: "تأكيد",
    saveChanges: "حفظ التعديلات",
    backToQueue: "العودة للحالات",
  },
} as const;

export function labelForCategory(cat: string | null | undefined, locale: Locale): string {
  if (!cat) return "-";
  return CATEGORY_LABELS[locale][cat] || cat;
}

export function labelForUrgency(val: string | null | undefined, locale: Locale): string {
  if (!val) return "-";
  return URGENCY_LABELS[locale][val] || val;
}

export function labelForState(val: string | null | undefined, locale: Locale): string {
  if (!val) return "-";
  return STATE_LABELS[locale][val] || val;
}

export function labelForChurn(val: string | null | undefined, locale: Locale): string {
  if (!val) return "-";
  return CHURN_LABELS[locale][val] || val;
}

export function labelForBucket(val: string | null | undefined, locale: Locale): string {
  if (!val) return "-";
  return BUCKET_LABELS[locale][val] || val;
}

export function labelForStatus(val: string | null | undefined, locale: Locale): string {
  if (!val) return "-";
  return STATUS_LABELS[locale][val] || val;
}

export function labelForSkill(val: string | null | undefined, locale: Locale): string {
  if (!val) return "-";
  return SKILL_LABELS[locale][val] || val;
}

export function labelForReviewReason(val: string | null | undefined, locale: Locale): string {
  if (!val) return "-";
  return REVIEW_REASON_LABELS[locale][val] || val;
}

export function labelForLanguageMix(val: string | null | undefined, locale: Locale): string {
  if (!val) return "-";
  return LANGUAGE_MIX_LABELS[locale][val] || val;
}

/** Sanitize raw backend allocator/runtime traces from queue summary lines. */
export function formatTicketSummary(
  ticket: { summary?: string | null; customer_request?: string | null; route_reason?: string | null },
  locale: Locale
): string {
  const raw = ticket.summary || ticket.customer_request || ticket.route_reason || "";
  if (!raw) return "-";
  if (/mkl_malloc|transcription failed|failed to allocate/i.test(raw)) {
    return locale === "ar"
      ? "تعذر تفريغ الملف الصوتي بسبب ضغط مؤقت على الذاكرة. افتح التذكرة للمراجعة أو إعادة المحاولة."
      : "Transcription paused due to a temporary worker memory limit, inspect ticket to retry.";
  }
  return raw;
}
