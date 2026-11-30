/** Arabic display text for messages produced by the V4 engines (the API returns English; the meaning is unchanged).
 *  Unknown strings fall back to the original English, so nothing is ever hidden. */
const EXACT: Record<string, string> = {
  // headlines
  'No substantial perfusion-related abnormality detected': 'لم يُرصد خلل جوهري مرتبط بالتروية',
  'Perfusion impairment suspected — mechanism indeterminate': 'يُشتبه بقصور في التروية — الأسباب المشتبهة: انسداد الأوعية الدقيقة، أو تضيّق الشعيرات، أو زيادة لزوجة الدم',
  'Perfusion impairment suspected — vessel-associated hypothesis supported': 'يُشتبه بقصور في التروية — فرضية السبب الوعائي مدعومة',
  'Perfusion impairment suspected — blood-associated hypothesis supported': 'يُشتبه بقصور في التروية — فرضية السبب الدموي مدعومة',
  'Insufficient data — no result issued': 'جودة الصور لا تكفي للقراءة — يُوصى بإعادة التصوير',
  // findings / hypotheses
  'no substantial asymmetry': 'لا يوجد عدم تماثل جوهري',
  'perfusion impairment suspected': 'يُشتبه بقصور في التروية',
  'not assessed': 'لم يُقيَّم',
  indeterminate: 'انسداد أو تضيّق أو زيادة لزوجة',
  'blood-associated': 'مرتبطة بالدم',
  'vessel-associated': 'مرتبطة بالوعاء',
  // mechanism reasons
  'No independent evidence supplied. DSA timing alone cannot separate blood-associated from vessel-associated mechanisms (see identifiability report).':
    'لتحديد السبب بدقة، أضف لزوجة الدم (تحليل مخبري) أو نتيجة اختبار التبديل بسائل مرجعي.',
  'Independent evidence is incomplete or contradictory.': 'الدليل المستقل ناقص أو متعارض.',
  // abstention reasons and warnings
  'Acquisition too short: contrast has not passed through the reference territory.': 'التصوير قصير جدًا: لم تمرّ الصبغة عبر المنطقة المرجعية.',
  'Contrast has not washed out of the reference territory within the acquisition.': 'لم تُغسل الصبغة من المنطقة المرجعية خلال مدة التصوير.',
  'Contrast-to-noise ratio too low.': 'نسبة التباين إلى الضجيج منخفضة جدًا.',
  'Fewer than 4 usable frames.': 'عدد الإطارات الصالحة أقل من 4.',
  'Frames were not in temporal order; re-ordered by acquisition time.': 'لم تكن الإطارات مرتبة زمنيًا؛ فأُعيد ترتيبها حسب وقت التصوير.',
  'Incomplete contrast passage in the reference territory: the acquisition ends before wash-out.': 'مرور الصبغة في المنطقة المرجعية غير مكتمل: التصوير ينتهي قبل خروج الصبغة.',
  'Input does not resemble a cerebral DSA run seen during development (out-of-distribution).': 'المدخل لا يشبه تصوير أوعية الدماغ الذي طُوّر عليه النظام (خارج التوزيع).',
  'Input is unusual compared with development data.': 'المدخل غير معتاد مقارنة ببيانات التطوير.',
  'Motion too large for reliable subtraction.': 'الحركة كبيرة جدًا ولا تسمح بطرح موثوق للخلفية.',
  'No frame rate supplied for the image sequence; 4 frames/s assumed.': 'لم يُحدَّد معدل الإطارات لسلسلة الصور؛ افتُرض 4 إطارات/ثانية.',
  'No frame timing in DICOM (Frame Time / Frame Time Vector); 4 frames/s assumed.': 'لا يوجد توقيت للإطارات في ملف DICOM؛ افتُرض 4 إطارات/ثانية.',
  'One territory is not adequately opacified (contralateral filling absent, too faint, or non-filling territory); no valid comparison.':
    'إحدى المنطقتين لم تمتلئ بالصبغة بشكل كافٍ (امتلاء الجهة المقابلة غائب أو ضعيف جدًا)؛ لا توجد مقارنة صالحة.',
  'Peak opacification of the affected territory is not inside the acquisition window (timing censored).': 'ذروة امتلاء المنطقة المتأثرة ليست داخل نافذة التصوير (التوقيت مقطوع).',
  'Several corrupted frames.': 'عدة إطارات تالفة.',
  'Temporal features could not be computed for both territories.': 'تعذّر حساب الخصائص الزمنية للمنطقتين.',
  'Vascular extraction failed.': 'فشل استخراج الأوعية.',
  // simulation assumptions and parameter status
  '0D Newtonian Poiseuille network; no pulsatility, autoregulation, collaterals or non-Newtonian rheology.':
    'شبكة بوازوي نيوتونية صفرية الأبعاد؛ دون نبض أو تنظيم ذاتي أو دوران جانبي أو سلوك جرياني غير نيوتوني.',
  'Baseline relative flow is an assumed scenario range (0.4–0.8 of normal); it is not estimated from the angiogram.':
    'التدفق النسبي الأساسي مدى افتراضي (0.4–0.8 من الطبيعي)؛ ولا يُقدَّر من صور الأوعية.',
  'Mechanism magnitudes are not identifiable from DSA: results are shown as a range across hypotheses.':
    'شدة الآلية غير قابلة للتحديد من صور DSA: النتائج تُعرض كمدى عبر الفرضيات.',
  'Hypothetical simulation only: not a prediction of treatment response, drug choice, dose or barrier safety.':
    'محاكاة افتراضية فقط: ليست تنبؤًا باستجابة العلاج أو اختيار الدواء أو الجرعة أو سلامة الحاجز.',
  'assumed unchanged': 'يُفترض ثباته دون تغيير',
  'calibrated per hypothesis to the same relative flow (not identifiable from DSA)': 'معايَر لكل فرضية على التدفق النسبي نفسه (غير قابل للتحديد من DSA)',
  'assumed idealised network (platform default)': 'شبكة مثالية مفترضة (الإعداد الافتراضي للمنصة)',
  'hypothetical user inputs': 'مدخلات افتراضية من المستخدم',
  'simulated (Poiseuille network solver)': 'محاكاة (حلّال شبكة بوازوي)',
  'assumed scenario range 0.4–0.8 of normal (DSA-derived estimate not validated: MAE 0.43 vs 0.13 for a constant)':
    'مدى افتراضي 0.4–0.8 من الطبيعي',
  'user-supplied value (not validated)': 'قيمة من المستخدم',
  affected_relative_flow: 'التدفق النسبي للمنطقة المتأثرة', territory_blood_volume: 'حجم الدم في المنطقة',
  // V6 one-sided reperfusion grade
  "V6 was developed on already-subtracted DSA only. This run was treated as raw; if it is a subtracted DSA export, set Subtraction to 'Already subtracted'.": 'طُوِّر V6 على تصويرات DSA مطروحة مسبقًا فقط. عومل هذا التصوير على أنه خام؛ وإذا كان تصوير DSA مطروحًا، فاختر «مطروحة مسبقًا» من خيار الطرح.',
  'Select the projection (frontal or lateral) for the one-sided grade.': 'اختر زاوية التصوير (أمامي أو جانبي) للحصول على تقييم الجهة الواحدة.',
  'Pattern leans toward POOR reperfusion (mTICI 0–2a)': 'النمط يميل إلى إعادة تروية ضعيفة (mTICI 0–2a)',
  'The server ran out of memory while analysing this run. Nothing was concluded; please try again.': 'نفدت ذاكرة الخادم أثناء تحليل هذا الملف. لم يُستخلص أي استنتاج؛ يُرجى المحاولة مرة أخرى.',
  'Analysis did not complete.': 'لم يكتمل التحليل.',
  'Borderline: the pattern sits between the two groups': 'حدّي: النمط بين الفئتين',
  'Pattern leans toward GOOD reperfusion (mTICI 2b–3)': 'النمط يميل إلى إعادة تروية جيدة (mTICI 2b–3)',
  'V7 needs one frontal (AP) and one lateral run of the same injection.': 'يتطلب V7 تصويرًا أماميًا (AP) وتصويرًا جانبيًا للحقنة نفسها.',
  // demonstration cases and data-type badges
  'No substantial abnormality': 'لا يوجد خلل جوهري',
  'Suspected perfusion impairment (left territory)': 'اشتباه بقصور التروية (المنطقة اليسرى)',
  'Low-quality acquisition (truncated run + motion)': 'تصوير منخفض الجودة (تصوير مبتور + حركة)',
  'Controlled mechanism simulation with independent evidence': 'محاكاة آلية مضبوطة مع دليل مستقل',
  SYNTHETIC: 'اصطناعية', 'USER UPLOAD': 'مرفوعة من المستخدم',
  'Grades reperfusion extent (mTICI).': 'تقيّم مدى إعادة التروية (mTICI).',
  'Accuracy on unseen patients: AUROC 0.72 (95 % CI 0.62–0.81).': 'الدقة على مرضى جدد: AUROC 0.72 (فترة ثقة 95 %: 0.62–0.81).',
  'Developed and tested on the AmTICIS dataset.': 'طُوِّرت واختُبرت على بيانات AmTICIS.',
  'Acquisition length alone: AUROC 0.70; V6 adjusted for it: 0.69.': 'طول التصوير وحده: AUROC 0.70؛ وV6 بعد ضبط أثره: 0.69.',
  'Grades reperfusion extent (mTICI) from both projections.': 'يقيّم مدى إعادة التروية (mTICI) من المنظرين.',
  'Cross-validated AUROC 0.77 on 411 injections (331 patients).': 'AUROC 0.77 بالتحقق المتقاطع على 411 حقنة (331 مريضًا).',
  'Uses the frontal and the lateral run of the same injection (already subtracted).': 'يستخدم التصوير الأمامي والجانبي للحقنة نفسها (مطروحين مسبقًا).',
  mechanism_magnitudes: 'شدة الآليات', network_geometry: 'هندسة الشبكة', intervention_effects: 'تأثيرات التدخل', flows: 'التدفقات',
};

/** English display wording for a few backend strings (the API text itself is unchanged). */
const EN_DISPLAY: Record<string, string> = {
  'Perfusion impairment suspected — mechanism indeterminate': 'Perfusion impairment suspected — possible causes: microvascular obstruction, capillary constriction or raised blood viscosity',
  'Insufficient data — no result issued': 'Image quality insufficient for a reading — repeat the acquisition',
  indeterminate: 'obstruction, constriction or raised viscosity',
  'No independent evidence supplied. DSA timing alone cannot separate blood-associated from vessel-associated mechanisms (see identifiability report).':
    'To pinpoint the cause, add blood viscosity (lab test) or a reference-fluid crossover result.',
  'assumed scenario range 0.4–0.8 of normal (DSA-derived estimate not validated: MAE 0.43 vs 0.13 for a constant)': 'assumed scenario range 0.4–0.8 of normal',
  'user-supplied value (not validated)': 'user-supplied value',
};

const PATTERNS: [RegExp, (m: RegExpMatchArray) => string][] = [
  [/^V6 could not analyse this run: fewer than 4 frames\.$/, () => 'تعذّر على V6 تحليل هذا التصوير: عدد الإطارات أقل من 4.'],
  [/^V6 could not analyse this run: field of view too small\.$/, () => 'تعذّر على V6 تحليل هذا التصوير: مجال الرؤية صغير جدًا.'],
  [/^V6 unavailable: (.*)$/, (m) => `V6 غير متاح: ${m[1]}`],
  [/^V7 needs both views analysable by the V6 feature code\. (.*)$/, (m) => `يتطلب V7 أن يكون المنظران كلاهما قابلين للتحليل. ${m[1]}`],
  [/^Second view could not be read: (.*)$/, (m) => `تعذّرت قراءة المنظر الثاني: ${m[1]}`],
  [/^V7 unavailable: (.*)$/, (m) => `V7 غير متاح: ${m[1]}`],
  [/^Vessel extent differs too much between territories \(ratio ([\d.]+)\); sides are not comparable\.$/, (m) => `يختلف امتداد الأوعية كثيرًا بين المنطقتين (النسبة ${m[1]})؛ فالجهتان غير قابلتين للمقارنة.`],
  [/^Overall data reliability (\d+)\/100 is below the issuing threshold \((\d+)\)\.$/, (m) => `موثوقية البيانات الإجمالية ${m[1]}/100 أقل من حد الإصدار (${m[2]}).`],
  [/^Only (\d+) usable frames \(minimum (\d+)\)\.$/, (m) => `${m[1]} إطارات صالحة فقط (الحد الأدنى ${m[2]}).`],
  [/^Patient\/table motion detected \(up to ([\d.]+) px, corrected rigidly\)\.$/, (m) => `رُصدت حركة للمريض أو الطاولة (حتى ${m[1]} بكسل، وصُحّحت).`],
  [/^Low contrast-to-noise ratio \(([\d.]+)\)\.$/, (m) => `نسبة التباين إلى الضجيج منخفضة (${m[1]}).`],
  [/^Vessel segmentation is unstable \(stability Dice ([\d.]+)\)\.$/, (m) => `تقسيم الأوعية غير مستقر (معامل الثبات ${m[1]}).`],
  [/^Implausible vessel extent \(([\d.]+) % of the image\)\.$/, (m) => `امتداد أوعية غير منطقي (${m[1]} % من الصورة).`],
  [/^Too many missing frames \((\d+) gaps\)\.$/, (m) => `عدد كبير من الإطارات المفقودة (${m[1]} فجوة).`],
  [/^Frame rate ([\d.]+)\/s is outside the supported range\.$/, (m) => `معدل الإطارات ${m[1]}/ث خارج النطاق المدعوم.`],
  [/^Independent evidence: normal viscosity ([\d.]+) and no recovery with reference fluid \(([\d.]+)\)\.$/, (m) => `دليل مستقل: لزوجة طبيعية ${m[1]} ولا تحسّن مع السائل المرجعي (${m[2]}).`],
  [/^Independent evidence: relative viscosity ([\d.]+), crossover recovery ([\d.]+)\.$/, (m) => `دليل مستقل: اللزوجة النسبية ${m[1]}، ونسبة التحسّن في اختبار التقاطع ${m[2]}.`],
  [/^Independent evidence: relative viscosity ([\d.]+)\.$/, (m) => `دليل مستقل: اللزوجة النسبية ${m[1]}.`],
];

export function backendText(s: string | null | undefined, lang: string): string {
  if (s == null) return '';
  if (lang !== 'ar') return EN_DISPLAY[s] ?? s;
  if (EXACT[s]) return EXACT[s];
  for (const [re, f] of PATTERNS) {
    const m = s.match(re);
    if (m) return f(m);
  }
  return s;
}
