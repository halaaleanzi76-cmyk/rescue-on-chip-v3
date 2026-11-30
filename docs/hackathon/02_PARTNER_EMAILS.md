# Partner email drafts (send from the team's own accounts)

Fill in the bracketed parts. Check each recipient's current address on their institution's or paper's page before
sending. Do not attach any patient data.

---

## 1. Saudi stroke centre (via the intern colleague) — Arabic

**الموضوع:** طلب شراكة بحثية: منصة لتقييم التروية الدماغية بعد قسطرة الجلطة

سعادة الدكتور [الاسم]، استشاري [الأشعة التداخلية العصبية / طب الأعصاب]،

السلام عليكم ورحمة الله وبركاته،

نحن فريق بحثي يضم [اسم طبيبة الامتياز]، طبيبة امتياز في [الجهة]، ومطوّر منصة Rescue-on-Chip. طوّرنا منصة تحلل صور القسطرة الدماغية (DSA) في نهاية عملية سحب الجلطة، وتقيّم مدى رجوع التروية للنسيج من تصوير بحقن من جهة واحدة.

اختبرنا المنصة بخطة مسجلة مسبقاً على 111 تصويراً لمرضى حقيقيين من قاعدة بيانات منشورة لم يرها النظام أثناء التطوير، وكانت النتيجة AUROC 0.72 (فترة الثقة 95%: 0.62 إلى 0.81) للتمييز بين التروية الضعيفة والجيدة (mTICI). وعند استخدام الصورتين الأمامية والجانبية لنفس الحقنة وصلت إلى AUROC 0.77 (0.73 إلى 0.82) بتحقق متقاطع مسجّل مسبقاً على 411 حقنة من 331 مريضاً، وهي زيادة مثبتة إحصائياً.

نطلب شراكة لدراسة استرجاعية بموافقة لجنة أخلاقيات البحث، تشمل:
1. التحقق الخارجي على مرضى مستشفاكم.
2. مقارنة مؤشر بطء العبور الدقيق في المنصة بتصوير التروية بعد القسطرة (CT أو MR perfusion) لقياس انعدام الجريان.

**المنصة تعمل داخل شبكة المستشفى، ولا تخرج أي صورة أو بيانات مريض.** نرسل البرنامج، ولا نستقبل البيانات.

نتشرف بلقاء قصير (15 دقيقة) لعرض المنصة.

مع خالص التقدير،
[الأسماء، والجهات، وأرقام التواصل]

---

## 2. DSA-NRP authors (UCLA) — English

**Subject:** Collaboration request: external test of a frozen DSA reperfusion model on your no-reflow cohort

Dear Dr. [corresponding author of arXiv 2506.17501],

We read your DSA-NRP work on predicting no-reflow from angiographic perfusion dynamics with great interest.

We have developed an open, frozen model that grades reperfusion from a single unilateral post-thrombectomy DSA run, plus
a frame-rate-independent "microvascular transit score" built on the angiographic markers your study highlighted
(decay time, peak slope, plateau). In a pre-registered test on unseen AmTICIS patients the reperfusion model reached
AUROC 0.72 (95 % CI 0.62–0.81), and 0.77 (0.73–0.82) when both views of the injection are used (pre-registered nested
cross-validation, 411 injections). No public dataset pairs DSA with a perfusion-based no-reflow reference, which is why
we are writing to you.

Would you consider running our frozen code locally on your cohort, so that no images leave UCLA, and sharing only
summary statistics (AUROC of our score against your MR-perfusion no-reflow label)? We would pre-register the analysis
before you run it and would welcome co-authorship.

We also noticed the code link in the paper (github.com/ShreeramAthreya/DSA_NRP) currently returns 404, in case that
is unintended.

Kind regards,
[names, affiliations]

---

## 3. AmTICIS / CVFSNet authors — English

**Subject:** AmTICIS: a pre-registered one-sided reperfusion model, and a question about external cohorts

Dear Dr. [corresponding author, CVFSNet, Medical Image Analysis 2025],

Thank you for releasing AmTICIS. We used it for a pre-registered study. A view-agnostic model developed only on
patient clusters of the official training list, then frozen, graded poor vs good reperfusion on the lateral runs of
unseen patients with AUROC 0.72 (95 % CI 0.62–0.81). Using the frontal and lateral runs together (V7, pre-registered nested
cross-validation on 411 injections / 331 patients) reached 0.77 (0.73–0.82), a supported +0.07 over one view. We note your
cross-view fusion result points in the same direction.

We are looking for an independent cohort for external validation. If you have access to another cohort, would you be
open to running our frozen code locally and sharing summary results? We would pre-register the analysis and offer
co-authorship.

Kind regards,
[names, affiliations]
